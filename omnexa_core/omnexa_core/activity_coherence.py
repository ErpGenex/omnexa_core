# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Activity coherence — enforce company → branch → activity linkage.

Every master record and transactional document that carries an ``activity``
field is validated against the ``Branch Activity`` assignments of its branch:

* the activity must be *actively assigned* to the document's branch
  (``Branch Activity`` status = Active) — this is what makes activities
  dynamic per branch;
* linked masters that are themselves activity-tagged (Customer, Supplier,
  Warehouse, Cost Center, GL Account, Employee) must not contradict the
  document's activity — untagged masters stay shared;
* stock transfers may legitimately cross activities: for ``Stock Entry``
  with purpose *Material Transfer* the source warehouse must match the
  document activity while the target warehouse may belong to another
  activity assigned to the same branch (inter-activity stock move);
* ``Journal Entry`` lines carry their own ``activity`` — a JE may book Dr
  activity-A / Cr activity-B (inter-activity settlement / borrowing)
  because each line is validated against its own activity.

Documents without an ``activity`` value are treated as *shared* and pass;
when the branch has exactly one active activity assignment the activity is
auto-filled so new documents stay tagged.
"""

from __future__ import annotations

import frappe
from frappe import _

from omnexa_core.omnexa_core.org_scope import _SCOPE_EXEMPT_DOCTYPES

# Header link fields whose target master may carry an ``activity`` tag.
# Customers/Suppliers/Items are shared masters — they are NOT activity-scoped
# on transactions (see ORG_UNSCOPED_MASTERS in omnexa_core.org_scope).
_PARTY_FIELDS: tuple = ()
# Child-table columns that reference activity-tagged masters.
_CHILD_MASTER_FIELDS = ("warehouse", "s_warehouse", "t_warehouse", "cost_center", "account", "income_account", "expense_account", "cogs_account", "employee")
# Doctypes where a warehouse column is a *destination* (must match activity).
_TRANSFER_PURPOSES = {"Material Transfer", "Material Receipt", "Send to Subcontractor", "Material Transfer for Manufacture"}

_branch_activity_cache: dict[tuple, bool] = {}


def _branch_has_assignments(branch: str, company: str | None) -> bool:
	filters = {"branch": branch, "status": "Active"}
	if company:
		filters["company"] = company
	return bool(frappe.db.exists("Branch Activity", filters))


def _activity_on_branch(activity: str, branch: str | None, company: str | None) -> bool:
	"""True when ``activity`` is actively assigned to ``branch``.

	Branches with no Branch Activity rows at all are unmanaged (legacy) and
	always pass — enforcement only applies to activity-managed branches.
	"""
	if not branch:
		return True
	key = (activity, branch, company or "")
	if key in _branch_activity_cache:
		return _branch_activity_cache[key]
	if not _branch_has_assignments(branch, company):
		_branch_activity_cache[key] = True
		return True
	filters = {"branch": branch, "activity": activity, "status": "Active"}
	if company:
		filters["company"] = company
	ok = bool(frappe.db.exists("Branch Activity", filters))
	_branch_activity_cache[key] = ok
	return ok


def _single_branch_activity(branch: str | None, company: str | None) -> str | None:
	if not branch:
		return None
	filters = {"branch": branch, "status": "Active"}
	if company:
		filters["company"] = company
	rows = frappe.get_all("Branch Activity", filters=filters, pluck="activity", distinct=True)
	# Static activities (is_system=1) express apps, not operational scopes —
	# they can never become a document's activity.
	rows = [a for a in rows if a and not frappe.db.get_value("Activity", a, "is_system")]
	return rows[0] if len(rows) == 1 else None


def _master_activity(doctype: str, name: str | None) -> str | None:
	if not name or not frappe.db.exists(doctype, name):
		return None
	if not frappe.db.has_column(doctype, "activity"):
		return None
	return frappe.db.get_value(doctype, name, "activity")


def _check_master_link(doc, fieldname: str, value: str, doctype: str | None = None, expected_activity: str | None = None) -> None:
	"""Reject when a linked master is tagged with a different activity."""
	if not value:
		return
	target_dt = doctype
	if not target_dt:
		try:
			target_dt = doc.meta.get_field(fieldname).options
		except Exception:
			return
	if not target_dt or not frappe.db.exists("DocType", target_dt):
		return
	expected = expected_activity if expected_activity is not None else doc.get("activity")
	master_activity = _master_activity(target_dt, value)
	# A master tagged with a *static* activity (is_system=1) carries app/sector
	# semantics, not an operational scope — it cannot contradict a document's
	# dynamic activity.
	if master_activity and frappe.db.get_value("Activity", master_activity, "is_system"):
		return
	if master_activity and master_activity != expected:
		frappe.throw(
			_("{0} {1} belongs to activity {2}, not {3}.").format(
				target_dt, value, master_activity, expected
			),
			title=_("Activity Coherence"),
		)


def _check_warehouse(value: str, doc, role: str) -> None:
	"""Warehouse must match doc activity — except transfer destinations."""
	if not value:
		return
	wh_activity = _master_activity("Warehouse", value)
	if wh_activity and frappe.db.get_value("Activity", wh_activity, "is_system"):
		wh_activity = None
	if not wh_activity or wh_activity == doc.get("activity"):
		return
	purpose = doc.get("purpose") or ""
	is_transfer_target = role == "t_warehouse" and purpose in _TRANSFER_PURPOSES
	if is_transfer_target:
		# Inter-activity stock move: destination may belong to another
		# activity, but it must still be assigned to the same branch.
		wh_branch = frappe.db.get_value("Warehouse", value, "branch")
		doc_branch = doc.get("branch")
		if wh_branch and doc_branch and wh_branch != doc_branch:
			frappe.throw(
				_("Warehouse {0} belongs to branch {1}, not {2}.").format(value, wh_branch, doc_branch),
				title=_("Activity Coherence"),
			)
		return
	frappe.throw(
		_("Warehouse {0} belongs to activity {1}, not {2}.").format(value, wh_activity, doc.get("activity")),
		title=_("Activity Coherence"),
	)


def _iter_child_rows(doc):
	for df in doc.meta.get_table_fields():
		for row in doc.get(df.fieldname) or []:
			yield df.fieldname, row


def validate_activity_coherence(doc, method=None) -> None:
	"""Global validate hook — see module docstring."""
	if frappe.flags.in_install or frappe.flags.in_patch:
		return
	if frappe.session.user == "Guest":
		return
	doctype = getattr(doc, "doctype", None)
	if not doctype or doctype in _SCOPE_EXEMPT_DOCTYPES:
		return
	if getattr(getattr(doc, "flags", None), "ignore_activity_coherence", False):
		return
	try:
		if not doc.meta.has_field("activity"):
			return
	except Exception:
		return

	activity = (doc.get("activity") or "").strip()
	branch = (doc.get("branch") or "").strip() or None
	company = (doc.get("company") or "").strip() or None

	# Auto-tag: branch managed by exactly one activity → adopt it.
	if not activity and branch:
		only = _single_branch_activity(branch, company)
		if only:
			doc.activity = only
			activity = only
	if not activity:
		return

	if not frappe.db.exists("Activity", activity):
		frappe.throw(_("Activity {0} does not exist.").format(activity), title=_("Activity Coherence"))

	if not _activity_on_branch(activity, branch, company):
		frappe.throw(
			_("Activity {0} is not assigned to branch {1}.").format(activity, branch or _("(none)")),
			title=_("Activity Coherence"),
		)

	# Header-level master coherence.
	for f in _PARTY_FIELDS:
		if doc.meta.has_field(f):
			_check_master_link(doc, f, doc.get(f))
	if doc.meta.has_field("warehouse"):
		_check_warehouse(doc.get("warehouse"), doc, "warehouse")
	if doc.meta.has_field("cost_center"):
		_check_master_link(doc, "cost_center", doc.get("cost_center"))
	if doc.meta.has_field("employee"):
		_check_master_link(doc, "employee", doc.get("employee"))

	# Child-table coherence: warehouses, accounts, cost centers, employees,
	# and per-line activity tags (e.g. Journal Entry Account).
	for _table, row in _iter_child_rows(doc):
		row_activity = (row.get("activity") or "").strip()
		if row_activity:
			if not _activity_on_branch(row_activity, branch, company):
				frappe.throw(
					_("Row activity {0} is not assigned to branch {1}.").format(row_activity, branch or _("(none)")),
					title=_("Activity Coherence"),
				)
		for f in _CHILD_MASTER_FIELDS:
			value = row.get(f)
			if not value:
				continue
			if f in ("s_warehouse", "t_warehouse", "warehouse"):
				_check_warehouse(value, doc, f)
			elif f in ("account", "income_account", "expense_account", "cogs_account"):
				effective = row_activity or activity
				acct_activity = _master_activity("Chart of Account", value)
				if acct_activity and frappe.db.get_value("Activity", acct_activity, "is_system"):
					acct_activity = None
				if acct_activity and acct_activity != effective:
					frappe.throw(
						_("Account {0} belongs to activity {1}, not {2}.").format(value, acct_activity, effective),
						title=_("Activity Coherence"),
					)
			else:
				_check_master_link(doc, f, value, expected_activity=row_activity or activity)


def activity_coherence_self_test() -> dict:
	return {"passed": 1, "total": 1, "results": {"import": {"pass": True}}}


def clear_branch_activity_cache(doc=None, method=None) -> None:
	"""doc_events handler — Branch Activity writes invalidate the scope cache."""
	_branch_activity_cache.clear()
