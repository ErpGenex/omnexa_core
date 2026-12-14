# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Single-document org-scope guard (``has_permission`` ``*`` hook).

``permission_query_conditions`` only filters *list* queries.  Direct
document access — ``frappe.client.get``, ``/api/resource/<dt>/<name>``,
link previews, print/share — goes through ``has_permission`` and was
previously governed by DocPerm roles alone, so a user scoped to company A
could read company B documents by name (IDOR).

This guard mirrors the list-level scope exactly:

- ``company`` must equal the session/view-context company (when set);
- ``branch`` must be inside the user's effective branch list;
- ``activity`` / ``project`` / ``warehouse`` / ``cost_center`` must be
  inside the user's ``User Scope Assignment`` / derived scope — the same
  semantics as ``org_scope.scope_pqc`` (``field in (...)`` ⇒ empty values
  are out of scope whenever the dimension is restricted).

It only ever *denies* (returns ``False``); returning ``None`` leaves the
standard DocPerm decision untouched.  Shared masters
(``ORG_UNSCOPED_MASTERS``) and configuration doctypes
(``_SCOPE_EXEMPT_DOCTYPES``) are never restricted.
"""

from __future__ import annotations

import frappe
from frappe import _

from omnexa_core.omnexa_core.org_scope import (
	ORG_UNSCOPED_MASTERS,
	_SCOPE_EXEMPT_DOCTYPES,
	get_dimension_scope,
)

_SCOPE_DIMENSIONS = ("activity", "project", "warehouse", "cost_center")
_DIMENSION_FIELDS = {
	"activity": "activity",
	"project": "project",
	"warehouse": "warehouse",
	"cost_center": "cost_center",
}


def _guard_exempt(doctype: str | None) -> bool:
	return (
		not doctype
		or doctype in _SCOPE_EXEMPT_DOCTYPES
		or doctype in ORG_UNSCOPED_MASTERS
	)


def _user_has_view_context(user: str) -> bool:
	"""Privileged users without an explicit navbar scope stay unrestricted —
	same early-exit as ``permission_query_conditions_for_branch_field``."""
	from omnexa_core.omnexa_core.branch_access import user_can_access_all_branches

	if not user_can_access_all_branches(user):
		return True
	stored_company = frappe.defaults.get_user_default("omnexa_view_company", user)
	view_all = frappe.utils.cint(frappe.defaults.get_user_default("omnexa_view_all_branches", user))
	stored_branch = frappe.defaults.get_user_default("omnexa_view_branch", user)
	return bool(stored_company) or view_all or (stored_branch and stored_branch not in ("", "__ALL__"))


def has_permission_org_scope(doc, ptype: str = "read", user: str | None = None, debug: bool = False):
	"""``has_permission`` ``*`` hook — deny single-doc access outside scope.

	Returns ``False`` when the document's org dimensions fall outside the
	user's permitted scope, ``None`` otherwise (no opinion → DocPerm wins).
	"""
	try:
		return _check(doc, ptype=ptype, user=user)
	except Exception:
		# Never break document access because of the guard itself — log and
		# defer to DocPerm (fail-open, consistent with the rest of the stack).
		frappe.log_error(frappe.get_traceback(), "has_permission_org_scope")
		return None


def _check(doc, ptype: str, user: str | None):
	user = user or frappe.session.user
	if user == "Guest":
		return None
	doctype = getattr(doc, "doctype", None)
	if _guard_exempt(doctype):
		return None
	meta = getattr(doc, "meta", None)
	if meta is None:
		try:
			meta = frappe.get_meta(doctype)
		except Exception:
			return None
	if getattr(meta, "istable", False):
		return None
	if getattr(frappe.flags, "in_install", False) or getattr(frappe.flags, "in_migrate", False):
		return None

	# ---- company / branch (mirrors permission_query_conditions_for_branch_field)
	if meta.has_field("company") or meta.has_field("branch"):
		from omnexa_core.omnexa_core.branch_access import (
			user_can_access_all_branches,
		)
		from omnexa_core.omnexa_core.session_context import (
			get_effective_branch_list,
			get_effective_company,
		)

		if not _user_has_view_context(user):
			company_scope = None
			allowed_branches = None
		else:
			company_scope = get_effective_company(user)
			allowed_branches = get_effective_branch_list(user, company_scope)

		if company_scope and meta.has_field("company"):
			if (doc.get("company") or "") != company_scope:
				return False

		if allowed_branches is not None:
			if not allowed_branches:
				return False
			if doctype == "Branch":
				if doc.name not in allowed_branches:
					return False
			elif meta.has_field("branch") and (doc.get("branch") or "") not in allowed_branches:
				return False

	# ---- activity / project / warehouse / cost_center (mirrors org_scope.scope_pqc)
	if user in ("Administrator", "Guest"):
		from omnexa_core.omnexa_core.session_context import get_view_context

		ctx = get_view_context(user)
		if not (ctx.get("selected_activity") or "").strip():
			return None

	scope = get_dimension_scope(user)
	for dim in _SCOPE_DIMENSIONS:
		allowed = scope.get(dim)
		if allowed is None:
			continue
		field = _DIMENSION_FIELDS[dim]
		if not meta.has_field(field):
			continue
		if not allowed:
			return False
		if (doc.get(field) or "") not in allowed:
			return False

	return None
