# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""T2.1/T2.2 — Unified organizational scope service.

Resolves the dimensions a user is allowed to see/write across:
company, branch, activity, project, warehouse, cost_center.

Design rules:
- ``None`` means *unrestricted* for that dimension.
- Existing finer-grained logic stays authoritative for company/branch
  (``branch_access`` + ``session_context`` view defaults); ``org_scope``
  adds the remaining dimensions (activity/project/warehouse/cost_center)
  and exposes one API for future dimensions (e.g. a User Scope Assignment
  doctype) without touching call sites.
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import get_table_name

from omnexa_core.omnexa_core.branch_access import (
	get_allowed_branches,
	user_can_access_all_branches,
)

ORG_SCOPE_DIMENSIONS = ("company", "branch", "activity", "project", "warehouse", "cost_center")

# DocType fields that carry each dimension (header-level only).
_DIMENSION_FIELDS = {
	"company": "company",
	"branch": "branch",
	"activity": "activity",
	"project": "project",
	"warehouse": "warehouse",
	"cost_center": "cost_center",
}

# Party/item masters are company-shared reference data: transaction screens
# must be able to pick any Customer/Supplier/Item regardless of the
# branch/activity/company tags stored on the master record itself.
ORG_UNSCOPED_MASTERS = frozenset({"Customer", "Supplier", "Item"})

# Doctypes that must never be scope-filtered (security/config masters).
_SCOPE_EXEMPT_DOCTYPES = {
	"Customer", "Supplier", "Item",
	"User", "Role", "Has Role", "User Permission", "User Branch Access",
	"Branch", "Company", "Activity", "Branch Activity", "Activity Manifest",
	"DocType", "DocField", "Module Def", "Workspace", "Page", "Report",
	"Role Template", "Access Change Log", "User Scope Assignment",
	# Cross-activity reference/config data — no single owning activity.
	"Regional Cost Factor", "Construction FIDIC Clause Reference",
	"Construction User NPS",
	# Shared company-level configuration & reference masters (multi-activity safe).
	"CoA Settings", "CoA Segment Schema Version", "CoA Reset Audit Log",
	"Company Partner Legal Setup", "Currency Exchange Rate", "Fiscal Year",
	"Leave Policy", "Mode of Payment", "POS Profile", "Project Template",
	"PM Project Template", "PM Template Stage",
	"Purchase Approval Rule", "Approval Limit", "Tax Rule", "CRM Activity",
	"Shipment Carrier", "Batch", "Serial Number",
	"HR Department", "HR Leave Type", "HR Shift Type",
	"HR Payroll Company Settings", "HR Biometric Device",
	"Fixed Asset Category", "Functional Location", "Asset Inspection Template",
	"Fixed Asset Auto Depreciation Policy", "Maintenance Strategy",
	"Asset Health Rule", "Asset Threshold Profile", "Asset Risk Matrix",
	"Hotel Floor Plan", "Hotel Functional Area", "Linen Item",
	"RFID Gateway", "RFID Reader",
	"Rental Rate Plan", "Rental Leasing Template", "Rental OTA Channel",
	"Rental Loyalty Tier", "Rental Vehicle Group", "Rental Geofence Zone",
	"Rental Station",
	"Kitchen Print Template", "Kitchen Printer", "Kitchen Station",
	"Menu Category", "Restaurant Floor", "Restaurant Table", "Delivery Zone",
	"Work Center", "Manufacturing Routing",
	"Distribution Zone", "Encryption Key", "Field Permission",
	"Trading Commission Rule",
	"Country Tax Settings", "ZATCA Company Settings", "Tax Authority Profile",
	"Signing Profile", "Demo Execution Log", "Event Audit Log", "Audit Log",
	"ZATCA Submission Log", "Country Tax Submission Log",
	"Engineering CDE Upload Log", "Engineering CDE Webhook Log",
	"Engineering Legal Signature Event", "Hospitality Audit Event",
	"RFID Scan Log",
	"Service Definition", "Service SLA Policy", "Service Escalation Rule",
	"Experience Tenant Theme", "Experience Portal Hub",
	# Company-wide governance/audit apps — not activity-scoped.
	"Operational Audit Issue", "Operational Compliance Mapping",
	"Operational Escalation Matrix", "Operational Loss Event",
	"Operational Risk Control", "Operational Risk Incident",
	"Compliance Control", "Compliance Control Test", "Compliance Evidence",
	"Compliance Exception", "Compliance Remediation",
	"Audit Alert", "Audit Balance Snapshot", "Audit Engagement",
	"Audit Evidence", "Audit Finding", "Audit Opinion Draft",
	"ALM Daily Run", "ALM Position Snapshot",
	# IAM registry/config — global security configuration, not org-scoped data.
	"IAM Application Registry", "IAM Access Exception", "IAM Access Review",
	"IAM Access Review Item", "IAM Approval Policy", "IAM Field Policy",
	"IAM Security Event",
	# Unified portal engine config (Portal Studio).
	"Portal", "Portal Access", "Portal Version",
}


def _meta_has_field(doctype: str, fieldname: str) -> bool:
	try:
		return frappe.get_meta(doctype).has_field(fieldname)
	except Exception:
		return False


def user_scope_values(user: str | None, dimension: str) -> list[str] | None:
	"""Explicit per-user dimension values from User Scope Assignment.

	Returns a list of allowed values, an empty list when the user has
	assignments that exclude this dimension entirely is NOT possible
	(assignments are per-value), or None when no assignments exist for
	the user+dimension (unrestricted / fall back to derived scope).
	"""
	user = user or frappe.session.user
	if user in ("Administrator", "Guest"):
		return None
	if not frappe.db.exists("DocType", "User Scope Assignment"):
		return None
	today_str = frappe.utils.today()
	rows = frappe.get_all(
		"User Scope Assignment",
		filters={"user": user, "dimension": dimension, "status": "Active"},
		fields=["value", "effective_from", "effective_to"],
	)
	if not rows:
		return None
	active = [
		r
		for r in rows
		if (not r.effective_from or r.effective_from <= today_str)
		and (not r.effective_to or r.effective_to >= today_str)
	]
	# Assignments exist but none currently effective -> deny dimension.
	return sorted({r.value for r in active if r.value})


def _selected_desk_activity(user: str | None = None) -> str | None:
	"""Activity picked in the desk top-bar filter (company → branch → activity).

	When set, it narrows every activity-scoped list/save to that single
	activity — this is the data-level half of the isolation model.
	"""
	try:
		from omnexa_core.omnexa_core.session_context import get_view_context
		from omnexa_core.omnexa_core.user_context import _coerce_activity_scalar

		return _coerce_activity_scalar(get_view_context(user).get("selected_activity")) or None
	except Exception:
		return None


def allowed_activities(user: str | None = None) -> list[str] | None:
	"""Activities a user may touch.

	Explicit ``User Scope Assignment`` rows win; otherwise derived from
	Branch Activity links (None = unrestricted). The desk top-bar activity
	filter further narrows the result to the selected activity.
	"""
	explicit = user_scope_values(user, "activity")
	if explicit is not None:
		allowed = explicit
	else:
		allowed = _derived_allowed_activities(user)
	selected = _selected_desk_activity(user)
	if selected:
		if allowed is None:
			return [selected]
		return [a for a in allowed if a == selected] or []
	return allowed


def _derived_allowed_activities(user: str | None = None) -> list[str] | None:
	user = user or frappe.session.user
	if user in ("Administrator", "Guest") or user_can_access_all_branches(user):
		return None
	if not frappe.db.table_exists("Branch Activity"):
		return None
	if not frappe.db.exists("DocType", "Branch Activity"):
		return None

	branches = get_allowed_branches(user)
	if branches is None:
		return None

	filters = {}
	if branches:
		filters["branch"] = ["in", branches]
	rows = frappe.get_all("Branch Activity", filters=filters, fields=["activity"], distinct=True)
	activities = sorted({r.activity for r in rows if r.activity})
	if not activities:
		# No branch-activity assignments configured -> do not over-restrict.
		return None
	return activities


def get_dimension_scope(user: str | None = None) -> dict:
	"""Full scope map for a user. None value = unrestricted dimension."""
	user = user or frappe.session.user
	return {
		"company": None,  # handled by session_context/branch_access view defaults
		"branch": None,   # handled by branch_access (allowed-branch lists)
		"activity": allowed_activities(user),
		"project": user_scope_values(user, "project"),
		"warehouse": user_scope_values(user, "warehouse"),
		"cost_center": user_scope_values(user, "cost_center"),
	}


def scope_pqc(doctype: str | None, user: str | None = None) -> str:
	"""SQL fragment restricting list queries by org-scope dimensions.

	Only dimensions that (a) have a configured user restriction and
	(b) exist as fields on the DocType produce filters. Company/branch are
	already covered by ``global_branch_permission_query_conditions`` and are
	skipped here to avoid duplicate/conflicting fragments.
	"""
	if not doctype or doctype in _SCOPE_EXEMPT_DOCTYPES:
		return ""
	user = user or frappe.session.user
	desk_activity = _selected_desk_activity(user)
	if user in ("Administrator", "Guest") and not desk_activity:
		return ""

	scope = get_dimension_scope(user)
	meta = frappe.get_meta(doctype)
	table = get_table_name(doctype, wrap_in_backticks=True)
	parts: list[str] = []

	for dim in ("activity", "project", "warehouse", "cost_center"):
		allowed = scope.get(dim)
		field = _DIMENSION_FIELDS[dim]
		if allowed is None or not meta.has_field(field):
			continue
		if not allowed:
			return "1=0"
		quoted = ", ".join(frappe.db.escape(v) for v in allowed)
		parts.append(f"{table}.`{field}` in ({quoted})")

	return " AND ".join(parts)


def validate_document_scope(doc, method=None, user: str | None = None) -> None:
	"""Save-time check: reject documents carrying out-of-scope dimension values.

	``method`` is the doc-event name injected by the hook composer (same
	convention as ``branch_access.enforce_branch_access``); ``user`` may be
	passed explicitly by internal callers.
	"""
	user = user or frappe.session.user
	doctype = getattr(doc, "doctype", None)
	if not doctype or doctype in _SCOPE_EXEMPT_DOCTYPES:
		return
	desk_activity = _selected_desk_activity(user)
	if user in ("Administrator", "Guest") and not desk_activity:
		return
	if getattr(getattr(doc, "flags", None), "ignore_org_scope", False):
		return

	scope = get_dimension_scope(user)
	meta = getattr(doc, "meta", None)
	if not meta:
		return

	for dim in ("activity", "project", "warehouse", "cost_center"):
		allowed = scope.get(dim)
		if allowed is None:
			continue
		field = _DIMENSION_FIELDS[dim]
		if not meta.has_field(field):
			continue
		value = doc.get(field)
		if value and value not in allowed:
			frappe.throw(
				_("Org scope: {0} value {1} is outside your permitted {2} scope.").format(
					doctype, value, dim.replace("_", " ")
				),
				title=_("Org Scope"),
			)


def org_scope_self_test() -> dict:
	"""Smoke test for isolation QA."""
	results = {}
	user = frappe.session.user
	scope = get_dimension_scope(user)
	results["scope_keys"] = {"pass": set(scope.keys()) == set(ORG_SCOPE_DIMENSIONS), "scope": scope}
	dt = "Journal Entry"
	frag = scope_pqc(dt, user)
	results["pqc_runs"] = {"pass": isinstance(frag, str)}
	return {"passed": sum(1 for r in results.values() if r.get("pass")), "total": len(results), "results": results}
