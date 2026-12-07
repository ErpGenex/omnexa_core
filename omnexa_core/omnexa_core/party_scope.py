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


# ---------------------------------------------------------------------------
# Fixed-activity resolution (company OR branch) — the visibility source of
# truth for scoped party masters. A party master shows when *any* fixed
# activity on the company or the effective branch maps to its allowed set.
# ---------------------------------------------------------------------------

#: Loose aliases → canonical activity key (covers Activity records whose
#: codes/names differ from the Company.business_activity vocabulary).
_ACTIVITY_ALIASES: dict[str, str] = {
	"health": "Healthcare",
	"healthcare": "Healthcare",
	"medical": "Healthcare",
	"صحي": "Healthcare",
	"رعاية صحية": "Healthcare",
	"education": "Education",
	"educational": "Education",
	"school": "Education",
	"nursery": "Nursery",
	"kindergarten": "Nursery",
	"تعليم": "Education",
	"تعليمي": "Education",
	"رياض أطفال": "Nursery",
}


def _canonical_activity_key(raw: str | None) -> str | None:
	"""Map an Activity record name/code or raw activity string to a canonical key."""
	if not raw:
		return None
	raw = str(raw).strip()
	if not raw:
		return None
	# Direct canonical match (case-insensitive) against the registry vocabulary.
	try:
		from omnexa_core.omnexa_core.activity_registry import ACTIVITIES
		for key in ACTIVITIES:
			if key.lower() == raw.lower():
				return key
	except Exception:
		pass
	norm = _normalize_company_activity(raw)
	if norm and norm != "General":
		return norm
	low = raw.lower()
	for alias, canon in _ACTIVITY_ALIASES.items():
		if alias in low or low in alias:
			return canon
	# app_slug hints for dynamic Activity records
	try:
		row = frappe.db.get_value("Activity", raw, ["activity_code", "app_slug"], as_dict=True)
	except Exception:
		row = None
	if row:
		for val in (row.get("activity_code"), row.get("app_slug")):
			if val:
				canon = _canonical_activity_key(val)
				if canon:
					return canon
	return norm if norm != "General" else None


def _doc_branch(doc) -> str | None:
	if doc is None:
		return None
	branch = getattr(doc, "branch", None) or (getattr(doc, "get", lambda *_: None)("branch"))
	return (branch or "").strip() or None


def _scope_branch(doc=None, user: str | None = None) -> str | None:
	"""Effective branch: document branch first, then the user's desk view branch."""
	branch = _doc_branch(doc)
	if branch:
		return branch
	try:
		from omnexa_core.omnexa_core.session_context import VIEW_ALL_BRANCHES, get_view_context
		view = get_view_context(user) or {}
		b = (view.get("branch") or "").strip()
		return None if b in ("", VIEW_ALL_BRANCHES) else b
	except Exception:
		return None


def _company_for_context(doc=None, user: str | None = None) -> str | None:
	company = None
	if doc is not None:
		company = getattr(doc, "company", None) or (getattr(doc, "get", lambda *_: None)("company"))
	if company and frappe.db.exists("Company", company):
		return company
	try:
		from omnexa_core.omnexa_core.session_context import get_effective_company
		eff = get_effective_company(user)
		return eff if eff and frappe.db.exists("Company", eff) else None
	except Exception:
		return None


def _fixed_branch_activities(company: str | None, branch: str | None) -> set[str]:
	"""Canonical activities fixed on a branch (or all company branches)."""
	if not frappe.db.exists("DocType", "Branch Activity"):
		return set()
	filters = {"status": "Active"}
	if branch:
		filters["branch"] = branch
	elif company:
		filters["company"] = company
	else:
		return set()
	try:
		from frappe.utils import today
		day = today()
		rows = frappe.get_all(
			"Branch Activity",
			filters=filters,
			fields=["activity", "effective_from", "effective_to"],
		)
	except Exception:
		return set()
	out: set[str] = set()
	for r in rows:
		eff_from = getattr(r, "effective_from", None)
		eff_to = getattr(r, "effective_to", None)
		if eff_from and str(eff_from) > day:
			continue
		if eff_to and str(eff_to) < day:
			continue
		canon = _canonical_activity_key(getattr(r, "activity", None))
		if canon:
			out.add(canon)
	return out


def activities_for_context(doc=None, user: str | None = None) -> set[str]:
	"""All canonical activities fixed on the company OR the effective branch.

	OR semantics per business rule: a scoped party master is visible when the
	company's fixed activity *or* the branch's fixed activity allows it.
	"""
	acts: set[str] = set()
	company = _company_for_context(doc, user)
	if company:
		company_act = _normalize_company_activity(first_company_activity_value(company))
		if company_act and company_act != "General":
			acts.add(company_act)
	branch = _scope_branch(doc, user)
	acts |= _fixed_branch_activities(company, branch)
	return acts


def party_scope_allows_for_context(doctype: str | None, doc=None, user: str | None = None) -> bool:
	"""True when any fixed activity (company or branch) permits ``doctype``."""
	if not is_party_scoped_doctype(doctype):
		return True
	allowed = PARTY_SCOPED_DOCTYPES[doctype]
	for act in activities_for_context(doc, user):
		if act in allowed:
			return True
	return False


def party_scope_permission_query_conditions(doctype: str | None, user: str | None = None) -> str:
	"""SQL fragment for list/report queries — hides scoped masters out of activity."""
	if not is_party_scoped_doctype(doctype):
		return ""
	if user in (None, "Administrator", "Guest") or _escape_scope_allows(user):
		return ""
	if party_scope_allows_for_context(doctype, user=user):
		return ""
	return "1=0"


def _deny_message_for(doctype: str, acts: set[str]) -> str:
	shown = ", ".join(sorted(acts)) if acts else "General"
	return _(
		"{0} is only available for the {1} activity (current fixed activities: {2}). "
		"Use Customer instead."
	).format(doctype, "/".join(sorted(PARTY_SCOPED_DOCTYPES[doctype])), shown)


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
	company = _company_for_context(doc, user)
	acts = activities_for_context(doc, user)
	if "Healthcare" in acts:
		return "hospital" if company_is_hospital(company) else "general"
	if acts & {"Education", "Nursery"}:
		return "education"
	return "general"


def party_kind_for_args(company: str | None = None, activity: str | None = None,
						user: str | None = None, branch: str | None = None) -> str:
	acts: set[str] = set()
	eff_company = company if company and frappe.db.exists("Company", company) else None
	if eff_company:
		act = _normalize_company_activity(first_company_activity_value(eff_company))
		if act != "General":
			acts.add(act)
	elif activity:
		canon = _canonical_activity_key(activity) or _normalize_company_activity(activity)
		if canon != "General":
			acts.add(canon)
	else:
		acts = activities_for_context(user=user)
	acts |= _fixed_branch_activities(eff_company, branch)
	if "Healthcare" in acts:
		return "hospital" if company_is_hospital(eff_company) else "general"
	if acts & {"Education", "Nursery"}:
		return "education"
	return "general"


def party_doctype_for_activity(activity: str | None = None) -> str:
	"""Canonical party master for an activity — Customer for everything else."""
	activity = _normalize_company_activity(activity) if activity else activity_for_context()
	return ACTIVITY_PARTY_DOCTYPE.get(activity, DEFAULT_PARTY_DOCTYPE)


def party_doctype_for_user(user: str | None = None, company: str | None = None,
						   branch: str | None = None) -> str:
	"""Canonical party master for the fixed activities in scope."""
	if company and frappe.db.exists("Company", company):
		acts = {_normalize_company_activity(first_company_activity_value(company))}
		acts.discard("General")
	else:
		acts = activities_for_context(user=user)
	if branch or company:
		acts |= _fixed_branch_activities(company, branch)
	for preferred in ("Healthcare", "Education", "Nursery"):
		if preferred in acts and preferred in ACTIVITY_PARTY_DOCTYPE:
			return ACTIVITY_PARTY_DOCTYPE[preferred]
	return DEFAULT_PARTY_DOCTYPE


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
	if party_scope_allows_doctype(doctype, activity) or party_scope_allows_for_context(doctype, doc, user):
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
	if not party_scope_allows_doctype(doctype, activity) and not party_scope_allows_for_context(doctype, doc):
		frappe.throw(_deny_message_for(doctype, activities_for_context(doc)), frappe.PermissionError)


@frappe.whitelist()
def resolve_party_doctype(company: str | None = None, activity: str | None = None,
						  branch: str | None = None) -> dict:
	"""Unified party resolution: Patient / Student / Customer per fixed activity."""
	if company:
		if not frappe.db.exists("Company", company):
			frappe.throw(_("Company not found"))
		acts = {_normalize_company_activity(first_company_activity_value(company))}
		acts.discard("General")
	elif activity:
		canon = _canonical_activity_key(activity) or _normalize_company_activity(activity)
		acts = {canon} if canon != "General" else set()
	else:
		acts = activities_for_context()
	acts |= _fixed_branch_activities(company, branch)
	party_doctype = DEFAULT_PARTY_DOCTYPE
	for preferred in ("Healthcare", "Education", "Nursery"):
		if preferred in acts and preferred in ACTIVITY_PARTY_DOCTYPE:
			party_doctype = ACTIVITY_PARTY_DOCTYPE[preferred]
			break
	return {
		"activity": activity_for_context(),
		"activities": sorted(acts),
		"party_doctype": party_doctype,
		"party_kind": party_kind_for_args(company=company, activity=activity, branch=branch),
		"scoped_doctypes": {
			dt: sorted(allowed) for dt, allowed in PARTY_SCOPED_DOCTYPES.items()
		},
	}
