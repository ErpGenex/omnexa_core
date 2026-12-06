# Copyright (c) 2026, ErpGenEx
"""Party-master scoping by company business activity.

Business rule: patient master data only exists inside the Healthcare
activity, student master data only inside the Education activity, and every
other activity resolves its counterparties to ``Customer``.

* ``has_permission`` blocks direct open/read/write of the scoped masters
  outside their activity (lists are already hidden via ``activity_pqc``).
* ``validate`` doc events stop API/import writes that bypass permissions.
* ``resolve_party_doctype`` is the unified resolution service other apps and
  desks should use instead of hard-coding party types.
"""

from __future__ import annotations

import frappe
from frappe import _

from omnexa_core.omnexa_core.app_visibility import _normalize_company_activity, get_user_company_activity
from omnexa_core.omnexa_core.company_activity_utils import first_company_activity_value
from omnexa_core.omnexa_core.isolation_middleware import get_isolation_context
from omnexa_core.omnexa_core.session_context import user_can_set_activity_menu_scope

#: Party master DocType → activities allowed to use it.
PARTY_SCOPED_DOCTYPES: dict[str, frozenset[str]] = {
	"Healthcare Patient": frozenset({"Healthcare"}),
	"Education Student": frozenset({"Education"}),
	"Nursery Student": frozenset({"Education", "Nursery"}),
}

#: Company activity → canonical party master DocType (fallback: Customer).
ACTIVITY_PARTY_DOCTYPE: dict[str, str] = {
	"Healthcare": "Healthcare Patient",
	"Education": "Education Student",
	"Nursery": "Nursery Student",
}

DEFAULT_PARTY_DOCTYPE = "Customer"


def _escape_scope_allows(user: str | None = None) -> bool:
	user = user or frappe.session.user
	try:
		ctx = get_isolation_context(user)
		return ctx.menu_scope == "all" and user_can_set_activity_menu_scope(user)
	except Exception:
		return False


def activity_for_context(doc=None, user: str | None = None) -> str:
	"""Normalized business activity for a document's company or the session user."""
	company = None
	if doc is not None:
		company = getattr(doc, "company", None) or (
			getattr(doc, "get", lambda *_: None)("company")
		)
	if company and frappe.db.exists("Company", company):
		return _normalize_company_activity(first_company_activity_value(company))
	return _normalize_company_activity(get_user_company_activity(user))


def is_party_scoped_doctype(doctype: str | None) -> bool:
	return bool(doctype) and doctype in PARTY_SCOPED_DOCTYPES


def party_scope_allows_doctype(doctype: str | None, activity: str | None = None) -> bool:
	"""True when ``doctype`` may be used under ``activity`` (unscoped → always)."""
	if not is_party_scoped_doctype(doctype):
		return True
	allowed = PARTY_SCOPED_DOCTYPES[doctype]
	activity = _normalize_company_activity(activity) if activity else activity_for_context()
	return activity in allowed


def company_is_hospital(company: str | None) -> bool:
	"""True when the company runs an Active Healthcare Facility of type Hospital."""
	if not company or not frappe.db.exists("DocType", "Healthcare Facility Profile"):
		return False
	return bool(frappe.db.exists(
		"Healthcare Facility Profile",
		{"company": company, "facility_type": "Hospital", "status": "Active"},
	))


def _activity_for_company_or_user(company: str | None, user: str | None) -> tuple[str, str | None]:
	"""Return (normalized activity, effective company)."""
	if company and frappe.db.exists("Company", company):
		return _normalize_company_activity(first_company_activity_value(company)), company
	from omnexa_core.omnexa_core.session_context import get_effective_company

	eff_company = get_effective_company(user)
	if eff_company and frappe.db.exists("Company", eff_company):
		return _normalize_company_activity(first_company_activity_value(eff_company)), eff_company
	return _normalize_company_activity(get_user_company_activity(user)), eff_company


def party_kind_for_context(doc=None, user: str | None = None) -> str:
	"""Resolve the visible party kind: ``hospital`` / ``education`` / ``general``.

	Patient is shown *only* for a company operating an actual Hospital —
	clinics, pharmacies and other healthcare facilities resolve to Customer.
	"""
	company = None
	if doc is not None:
		company = getattr(doc, "company", None) or (
			getattr(doc, "get", lambda *_: None)("company")
		)
	activity, eff_company = _activity_for_company_or_user(company, user)
	if activity == "Healthcare":
		return "hospital" if company_is_hospital(eff_company or company) else "general"
	if activity == "Education":
		return "education"
	return "general"


def party_kind_for_args(company: str | None = None, activity: str | None = None,
						user: str | None = None) -> str:
	if company and frappe.db.exists("Company", company):
		act = _normalize_company_activity(first_company_activity_value(company))
		eff_company = company
	elif activity:
		act = _normalize_company_activity(activity)
		eff_company = company
	else:
		act, eff_company = _activity_for_company_or_user(None, user)
	if act == "Healthcare":
		return "hospital" if company_is_hospital(eff_company) else "general"
	if act == "Education":
		return "education"
	return "general"


def party_doctype_for_activity(activity: str | None = None) -> str:
	"""Canonical party master for an activity — Customer for everything else."""
	activity = _normalize_company_activity(activity) if activity else activity_for_context()
	return ACTIVITY_PARTY_DOCTYPE.get(activity, DEFAULT_PARTY_DOCTYPE)


def party_doctype_for_user(user: str | None = None, company: str | None = None) -> str:
	if company and frappe.db.exists("Company", company):
		activity = _normalize_company_activity(first_company_activity_value(company))
	else:
		activity = _normalize_company_activity(get_user_company_activity(user))
	return ACTIVITY_PARTY_DOCTYPE.get(activity, DEFAULT_PARTY_DOCTYPE)


def _deny_message(doctype: str, activity: str) -> str:
	return _(
		"{0} is only available for the {1} activity (current activity: {2}). "
		"Use Customer instead."
	).format(doctype, "/".join(sorted(PARTY_SCOPED_DOCTYPES[doctype])), activity)


def has_permission(doc, ptype: str = "read", user: str | None = None) -> bool | None:
	"""Frappe ``has_permission`` hook for the scoped party masters."""
	if user in (None, "Administrator", "Guest"):
		return None
	doctype = getattr(doc, "doctype", None)
	if not is_party_scoped_doctype(doctype):
		return None
	if _escape_scope_allows(user):
		return None
	activity = activity_for_context(doc, user)
	if party_scope_allows_doctype(doctype, activity):
		return None
	return False


def validate_party_scope(doc, method=None) -> None:
	"""``validate`` doc event — hard block on writes outside the party's activity."""
	doctype = getattr(doc, "doctype", None)
	if not is_party_scoped_doctype(doctype):
		return
	if _escape_scope_allows():
		return
	activity = activity_for_context(doc)
	if not party_scope_allows_doctype(doctype, activity):
		frappe.throw(_deny_message(doctype, activity), frappe.PermissionError)


@frappe.whitelist()
def resolve_party_doctype(company: str | None = None, activity: str | None = None) -> dict:
	"""Unified party resolution: Patient / Student / Customer per activity."""
	if company:
		if not frappe.db.exists("Company", company):
			frappe.throw(_("Company not found"))
		act = _normalize_company_activity(first_company_activity_value(company))
	elif activity:
		act = _normalize_company_activity(activity)
	else:
		act = activity_for_context()
	return {
		"activity": act,
		"party_doctype": ACTIVITY_PARTY_DOCTYPE.get(act, DEFAULT_PARTY_DOCTYPE),
		"party_kind": party_kind_for_args(company=company, activity=activity),
		"scoped_doctypes": {
			dt: sorted(acts) for dt, acts in PARTY_SCOPED_DOCTYPES.items()
		},
	}
