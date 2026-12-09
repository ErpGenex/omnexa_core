from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import flt, cint

RULED_DOCTYPES = {
	"Journal Entry",
	"Payment Entry",
	"Sales Invoice",
	"Purchase Invoice",
	"Delivery Note",
	"Purchase Receipt",
	"Stock Entry",
}

# child table fieldname → doctype, checked in order for dimension enforcement
_DIMENSION_CHILD_TABLES = ("accounts", "items", "stock_entry_details", "references")


def _rule_applies(rule: dict, doc, amount: float, doc_activities: set | None = None) -> bool:
	if not cint(rule.get("is_active")):
		return False
	if (rule.get("doctype_name") or "") != (doc.doctype or ""):
		return False
	if rule.get("company") and rule.get("company") != doc.get("company"):
		return False
	if rule.get("branch") and doc.meta.has_field("branch") and rule.get("branch") != doc.get("branch"):
		return False
	entry_type = (rule.get("entry_type") or "").strip()
	if entry_type:
		doc_entry_type = ""
		if doc.meta.has_field("entry_type"):
			doc_entry_type = (doc.get("entry_type") or "").strip()
		elif doc.meta.has_field("payment_purpose"):
			doc_entry_type = (doc.get("payment_purpose") or "").strip()
		if entry_type.lower() != doc_entry_type.lower():
			return False
	if rule.get("activity") and rule.get("activity") not in (doc_activities or _doc_activities(doc)):
		return False
	min_amount = flt(rule.get("min_amount"))
	max_amount = flt(rule.get("max_amount"))
	if amount < min_amount:
		return False
	if max_amount and amount > max_amount:
		return False
	return True


def _doc_amount(doc) -> float:
	if doc.doctype == "Journal Entry":
		return sum(flt(r.get("debit")) for r in (doc.get("accounts") or []))
	if doc.doctype == "Payment Entry":
		return flt(doc.get("paid_amount"))
	if doc.doctype in {"Sales Invoice", "Purchase Invoice"}:
		return flt(doc.get("grand_total"))
	if doc.doctype in {"Delivery Note", "Purchase Receipt"}:
		return flt(doc.get("base_grand_total") or doc.get("grand_total"))
	return 0.0


def _gl_account_activity(account: str) -> str:
	if not account:
		return ""
	return frappe.db.get_value("Chart of Account", account, "activity") or ""


def _doc_activities(doc) -> set:
	"""All activities a document is related to (header field, line activity, or GL account activity)."""
	activities = set()
	if doc.meta.has_field("activity") and doc.get("activity"):
		activities.add(doc.get("activity"))
	for fieldname in _DIMENSION_CHILD_TABLES:
		for row in doc.get(fieldname) or []:
			if row.get("activity"):
				activities.add(row.get("activity"))
			elif doc.doctype == "Journal Entry" and row.get("account"):
				ga_activity = _gl_account_activity(row.get("account"))
				if ga_activity:
					activities.add(ga_activity)
	return activities


def _dimension_lines(doc, fieldname: str) -> list:
	"""Child rows of the first table that carries the given dimension field."""
	for table_field in _DIMENSION_CHILD_TABLES:
		rows = doc.get(table_field) or []
		if not rows:
			continue
		child_meta = frappe.get_meta(doc.meta.get_field(table_field).options)
		if child_meta.has_field(fieldname):
			return rows
	return []


def _fail(rule: dict, msg: str):
	frappe.throw(msg.format(rule.get("name")), title=_("Compliance"))


def enforce_posting_rules(doc):
	"""Apply matched Finance Posting Rule constraints to posting documents."""
	if not getattr(doc, "doctype", None):
		return
	if doc.doctype not in RULED_DOCTYPES:
		return
	if not (frappe.db.exists("DocType", "Finance Posting Rule") and frappe.db.table_exists("Finance Posting Rule")):
		return

	rules = frappe.get_all(
		"Finance Posting Rule",
		filters={"is_active": 1, "doctype_name": doc.doctype},
		fields=[
			"name",
			"is_active",
			"doctype_name",
			"company",
			"branch",
			"entry_type",
			"activity",
			"required_activity",
			"min_amount",
			"max_amount",
			"required_cost_center",
			"required_project",
			"enforce_reference",
		],
		limit_page_length=500,
	)
	if not rules:
		return

	amount = _doc_amount(doc)
	doc_activities = _doc_activities(doc)
	matched = [r for r in rules if _rule_applies(r, doc, amount, doc_activities)]
	if not matched:
		return

	for rule in matched:
		if cint(rule.get("required_activity")):
			if not doc_activities:
				_fail(rule, _("Finance rule {0}: Activity is required."))
			elif doc.doctype == "Journal Entry":
				for row in doc.get("accounts") or []:
					line_activity = row.get("activity") or _gl_account_activity(row.get("account"))
					if not line_activity:
						_fail(rule, _("Finance rule {0}: Activity is required for all lines."))
			elif doc.meta.has_field("activity") and not (doc.get("activity") or "").strip():
				_fail(rule, _("Finance rule {0}: Activity is required."))
		if cint(rule.get("required_cost_center")):
			lines = _dimension_lines(doc, "cost_center")
			if doc.doctype == "Journal Entry":
				lines = doc.get("accounts") or []
			if lines:
				for row in lines:
					if not (row.get("cost_center") or "").strip():
						_fail(rule, _("Finance rule {0}: Cost Center is required for all lines."))
			elif doc.meta.has_field("cost_center") and not (doc.get("cost_center") or "").strip():
				_fail(rule, _("Finance rule {0}: Cost Center is required."))
		if cint(rule.get("required_project")):
			lines = _dimension_lines(doc, "project")
			if doc.doctype == "Journal Entry":
				lines = doc.get("accounts") or []
			if lines:
				for row in lines:
					if not (row.get("project") or "").strip():
						_fail(rule, _("Finance rule {0}: Project is required for all lines."))
			elif doc.meta.has_field("project") and not (doc.get("project") or "").strip():
				_fail(rule, _("Finance rule {0}: Project is required."))
		if cint(rule.get("enforce_reference")):
			ref = (doc.get("reference") or "").strip() if doc.meta.has_field("reference") else ""
			ext = (doc.get("external_reference") or "").strip() if doc.meta.has_field("external_reference") else ""
			if not (ref or ext):
				_fail(rule, _("Finance rule {0}: Reference or External Reference is required."))
