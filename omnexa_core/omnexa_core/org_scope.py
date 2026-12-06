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

# Doctypes that must never be scope-filtered (security/config masters).
_SCOPE_EXEMPT_DOCTYPES = {
	"User", "Role", "Has Role", "User Permission", "User Branch Access",
	"Branch", "Company", "Activity", "Branch Activity", "Activity Manifest",
	"DocType", "DocField", "Module Def", "Workspace", "Page", "Report",
	"Role Template", "Access Change Log", "User Scope Assignment",
}


def _meta_has_field(doctype: str, fieldname: str) -> bool:
	try:
		return frappe.get_meta(doctype).has_field(fieldname)
	except Exception:
		return False


def allowed_activities(user: str | None = None) -> list[str] | None:
	"""Activities a user may touch, derived from Branch Activity links.

	Returns None (unrestricted) when the user can access all branches or when
	the site has no Branch Activity assignments at all (nothing configured yet).
	"""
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
		"project": None,      # reserved: future User Scope Assignment doctype
		"warehouse": None,    # reserved
		"cost_center": None,  # reserved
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
	if user in ("Administrator", "Guest"):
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
	if user in ("Administrator", "Guest"):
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
