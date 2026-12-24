# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

from __future__ import annotations

import frappe
from frappe import _

from omnexa_core.omnexa_core.branch_access import (
	get_allowed_branches,
	get_default_branch,
	get_default_company,
	user_can_access_all_branches,
)


def _branch_belongs_to_company(branch: str | None, company: str | None) -> bool:
	if not branch or not frappe.db.exists("Branch", branch):
		return False
	if not company:
		return True
	return frappe.db.get_value("Branch", branch, "company") == company


def _resolve_doc_branch(doc, company: str | None) -> str | None:
	if user_can_access_all_branches():
		from omnexa_core.omnexa_core.session_context import get_view_context

		ctx = get_view_context()
		if ctx.get("branch") and not ctx.get("view_all_branches"):
			candidate = ctx["branch"]
			if _branch_belongs_to_company(candidate, company or ctx.get("company")):
				return candidate
		if company:
			return get_default_branch(company)
		if ctx.get("company"):
			return get_default_branch(ctx["company"])
		return None

	if company:
		allowed = get_allowed_branches(company=company) or []
		if allowed:
			default = get_default_branch(company)
			if default and default in allowed:
				return default
			return allowed[0]
	return None


def apply_company_branch_defaults(doc, method=None, navbar_activity: bool = True):
	"""Populate company/branch from desk navbar context (no manual entry on forms)."""
	if frappe.flags.in_install:
		return
	if not getattr(frappe.local, "session", None):
		return
	if frappe.session.user == "Guest":
		return
	if doc.doctype in ("Company", "Branch", "User Branch Access"):
		return
	if doc.docstatus != 0:
		return

	try:
		has_company = doc.meta.has_field("company")
		has_branch = doc.meta.has_field("branch")
	except Exception:
		return

	if not has_company and not has_branch:
		return

	from omnexa_core.omnexa_core.session_context import get_view_context

	ctx = get_view_context()
	navbar_company = ctx.get("company") or get_default_company()

	if has_company and navbar_company and not (doc.get("company") or "").strip():
		doc.company = navbar_company

	company = doc.get("company") if has_company else None

	if has_branch:
		if not (doc.get("branch") or "").strip():
			if ctx.get("branch") and not ctx.get("view_all_branches"):
				doc.branch = ctx["branch"]
			elif company:
				resolved = _resolve_doc_branch(doc, company)
				if resolved:
					doc.branch = resolved

	if has_branch and doc.get("branch") and not _branch_belongs_to_company(doc.branch, company):
		_apply_company_currency_default(doc)
		return

	_apply_company_currency_default(doc)
	_apply_activity_default(doc, ctx, navbar_fallback=navbar_activity)


@frappe.whitelist()
def get_navbar_form_defaults() -> dict:
	"""Company/branch defaults for desk forms from navbar context."""
	from omnexa_core.omnexa_core.session_context import get_view_context

	ctx = get_view_context()
	company = ctx.get("company") or get_default_company()
	branch = None
	if ctx.get("branch") and not ctx.get("view_all_branches"):
		branch = ctx["branch"]
	elif company:
		branch = get_default_branch(company)
	return {
		"company": company,
		"branch": branch,
		"context": ctx,
	}


#: Link fields that can carry an owning project/contract, in priority order.
_ACTIVITY_LINK_FIELDS = (
	"project_contract", "project", "subcontract_work_order", "ipc_certificate",
	"construction_change_order", "boq_item",
)


def _resolve_activity_from_links(doc) -> str | None:
	"""Derive ``activity`` from the doc's project/contract/party links.

	Walks up to two hops: doc → link DocType → its project/contract →
	``Project.activity`` (or the linked party master's own ``activity``).
	"""
	try:
		if not doc.meta.has_field("activity") or (doc.get("activity") or "").strip():
			return None
	except Exception:
		return None

	def _activity_of(doctype: str, name: str) -> str | None:
		if not name or not frappe.db.exists(doctype, name):
			return None
		try:
			if frappe.get_meta(doctype).has_field("activity"):
				act = frappe.db.get_value(doctype, name, "activity")
				if act:
					return act
		except Exception:
			pass
		# Transactional docs without their own activity: hop to project links.
		for fld in ("project", "project_contract"):
			try:
				if frappe.get_meta(doctype).has_field(fld):
					linked = frappe.db.get_value(doctype, name, fld)
					if linked:
						return _activity_of("Project Contract" if fld == "project_contract" else "Project", linked)
			except Exception:
				continue
		return None

	for fld in _ACTIVITY_LINK_FIELDS:
		try:
			if not doc.meta.has_field(fld):
				continue
		except Exception:
			continue
		linked = (doc.get(fld) or "").strip()
		if not linked:
			continue
		# Map link field → target DocType via field options.
		try:
			options = next(
				(f.options for f in doc.meta.fields if f.fieldname == fld), None)
		except Exception:
			options = None
		if not options:
			continue
		act = _activity_of(options, linked)
		if act:
			return act
	return None


def _is_system_activity(name: str | None) -> bool:
	if not name:
		return False
	try:
		return bool(frappe.db.get_value("Activity", name, "is_system"))
	except Exception:
		return False


def _coerce_activity_scalar(value) -> str:
	"""Normalize an activity value to a plain string.

	Client scope code has occasionally shipped the whole call payload
	(e.g. ``{"message": {"activity": "SIM-A4"}}``) into the ``activity``
	field; a non-string here breaks Link validation with a SQL error.
	"""
	if value is None:
		return ""
	if isinstance(value, str):
		return value.strip()
	if isinstance(value, dict):
		for key in ("activity", "selected_activity", "name", "value"):
			inner = value.get(key)
			if isinstance(inner, str) and inner.strip():
				return inner.strip()
		msg = value.get("message")
		if isinstance(msg, dict):
			return _coerce_activity_scalar(msg)
		return ""
	return str(value).strip()


def _sanitize_doc_activity(doc) -> None:
	"""Force ``doc.activity`` to a scalar string before validation runs."""
	try:
		if not getattr(doc, "meta", None) or not doc.meta.has_field("activity"):
			return
		current = doc.get("activity")
		if current is None or isinstance(current, str):
			return
		coerced = _coerce_activity_scalar(current)
		doc.activity = coerced
		if coerced != current:
			frappe.log_error(
				f"Coerced non-scalar activity on {getattr(doc, 'doctype', '?')} "
				f"{getattr(doc, 'name', '?')}: {current!r} -> {coerced!r}",
				"activity scalar coercion",
			)
	except Exception:
		pass


def _apply_activity_default(doc, ctx: dict | None = None, navbar_fallback: bool = True) -> None:
	"""Auto-fill ``activity``: linked project/party masters first, then the
	activity selected in the top-bar (navbar) scope filter."""
	try:
		_sanitize_doc_activity(doc)
		if not doc.meta.has_field("activity"):
			return
		if (doc.get("activity") or "").strip():
			return
		act = _resolve_activity_from_links(doc)
		if not act and navbar_fallback and ctx:
			act = (_coerce_activity_scalar(ctx.get("selected_activity"))
				   or _coerce_activity_scalar(ctx.get("activity"))) or None
		if act:
			from omnexa_core.omnexa_core.activity_catalog import canonical_activity

			act = canonical_activity(act)
			if _is_system_activity(act):
				# Static/system activities belong to Company/Branch settings only —
				# never auto-assign them to transactional documents.
				act = None
		doc.activity = act or ""
	except Exception:
		frappe.log_error(frappe.get_traceback(), "activity default resolution failed")


#: Apps whose contexts are excluded from client org-dimension binding.
_CLIENT_ORG_EXCLUDED_APPS = {"omnexa_healthcare", "omnexa_education"}


def _context_app_slug(ctx: dict | None) -> str:
	act = ((ctx or {}).get("selected_activity") or (ctx or {}).get("activity") or "").strip()
	if not act:
		return ""
	try:
		return (frappe.db.get_value("Activity", act, "app_slug") or "").strip()
	except Exception:
		return ""


def apply_client_org_defaults(doc, method=None):
	"""Bind client master data (Customer / Party) to the company, branch and
	activity chosen in the top-bar filters.

	Under Healthcare / Education contexts the activity dimension is left to
	the vertical masters (Patient / Student) instead of the org filter.
	"""
	if frappe.flags.in_install or not getattr(frappe.local, "session", None):
		return
	if frappe.session.user == "Guest":
		return
	try:
		from omnexa_core.omnexa_core.session_context import get_view_context
		ctx = get_view_context()
	except Exception:
		ctx = {}
	navbar_activity = _context_app_slug(ctx) not in _CLIENT_ORG_EXCLUDED_APPS
	apply_company_branch_defaults(doc, navbar_activity=navbar_activity)


def _apply_company_currency_default(doc) -> None:
	"""Set transaction currency from company before compliance / validate (field name: currency)."""
	try:
		if not doc.meta.has_field("currency") or (doc.get("currency") or "").strip():
			return
	except Exception:
		return
	company = doc.get("company") if doc.meta.has_field("company") else None
	if not company:
		return
	comp_curr = frappe.db.get_value("Company", company, "default_currency")
	if comp_curr:
		doc.currency = comp_curr


def get_allowed_branches_for_current_doc(doc) -> list[str] | None:
	company = getattr(doc, "company", None)
	if user_can_access_all_branches():
		from omnexa_core.omnexa_core.session_context import get_effective_branch_list

		allowed = get_effective_branch_list(company=company)
		return allowed
	return get_allowed_branches(company=company)


# ---------------------------------------------------------------------------
# Top-bar org scope pinning + activity scope enforcement
# ---------------------------------------------------------------------------


def _scope_exempt_doctypes() -> frozenset:
	"""Doctypes exempt from scope pinning/validation — shared reference data,
	configuration screens and activity-administration DocTypes."""
	try:
		from omnexa_core.omnexa_core.org_scope import _SCOPE_EXEMPT_DOCTYPES
		exempt = set(_SCOPE_EXEMPT_DOCTYPES)
	except Exception:
		exempt = set()
	exempt.update({
		"Global Defaults", "System Settings", "Navbar Settings",
		"Activity Template", "Activity Field Visibility", "Role Template Activity",
		"Workflow Template",
	})
	return frozenset(exempt)


def _is_interactive_form_save() -> bool:
	"""True for desk form saves — ``frappe.client.*``/``savedocs`` send the
	document JSON under ``doc`` in form_data. REST API writes, data imports
	and background jobs don't, so they keep their explicit values."""
	form_dict = getattr(frappe.local, "form_dict", None) or {}
	return "doc" in form_dict or "docs" in form_dict


def pin_org_dimensions_from_context(doc, method=None):
	"""Pin ``company``/``branch``/``activity`` to the top-bar scope.

	replaces whatever the form sent — the top bar is the single source of
	truth for these dimensions on interactive saves. Skipped for child
	rows, submitted/cancelled documents, exempt configuration DocTypes and
	non-interactive writes (API/import/jobs).
	"""
	if (
		getattr(frappe.flags, "in_install", False)
		or getattr(frappe.flags, "in_migrate", False)
		or getattr(frappe.flags, "in_patch", False)
		or getattr(frappe.flags, "in_import", False)
	):
		return
	if not getattr(frappe.local, "session", None) or frappe.session.user == "Guest":
		return
	doctype = getattr(doc, "doctype", None)
	if not doctype or doctype in _scope_exempt_doctypes():
		return
	try:
		meta = doc.meta
		if meta is None or getattr(meta, "istable", False):
			return
		if doc.docstatus != 0:
			return
	except Exception:
		return
	_sanitize_doc_activity(doc)
	if not _is_interactive_form_save():
		return
	try:
		from omnexa_core.omnexa_core.session_context import get_view_context
		ctx = get_view_context()
	except Exception:
		return

	company = _coerce_activity_scalar(ctx.get("company"))
	branch = _coerce_activity_scalar(ctx.get("branch"))
	view_all = bool(ctx.get("view_all_branches"))
	activity = _coerce_activity_scalar(ctx.get("selected_activity"))
	if activity:
		from omnexa_core.omnexa_core.activity_catalog import canonical_activity

		activity = canonical_activity(activity)
		if _is_system_activity(activity):
			# Static/system activities are settings-only — never pin them onto
			# transactional documents.
			activity = ""

	try:
		if company and meta.has_field("company"):
			doc.company = company
		if branch and not view_all and meta.has_field("branch"):
			doc.branch = branch
		if activity and meta.has_field("activity"):
			doc.activity = activity
	except Exception:
		frappe.log_error(frappe.get_traceback(), "pin_org_dimensions_from_context")
		return

	# Consistency: a pinned company must never keep a branch that belongs to a
	# different company (e.g. stale form value under "All branches" view).
	# Reset to the company's default branch instead of failing validation.
	try:
		if (
			meta.has_field("branch")
			and meta.has_field("company")
			and doc.get("branch")
			and doc.get("company")
			and not _branch_belongs_to_company(doc.branch, doc.company)
		):
			doc.branch = get_default_branch(doc.company) or ""
	except Exception:
		pass


def _activity_assigned_to_doc_scope(activity: str, branch: str | None, company: str | None) -> bool:
	"""True when ``activity`` may be used on a document of this scope.

	Delegates to ``activity_coherence._activity_on_branch`` for branched
	documents (unmanaged branches pass, managed branches require an Active
	``Branch Activity`` row). Documents without a branch fall back to a
	company-level check: the activity must be assigned to at least one
	branch of the company.
	"""
	from omnexa_core.omnexa_core.activity_coherence import _activity_on_branch

	if not activity:
		return True
	if branch:
		return _activity_on_branch(activity, branch, company)
	if company:
		filters = {"activity": activity, "company": company, "status": "Active"}
		return bool(frappe.db.exists("Branch Activity", filters))
	return True


def validate_activity_scope(doc, method=None) -> None:
	"""``validate`` — every ``activity`` value (header + child rows) must be
	dynamically assigned to the document's branch/company scope.

	Complements ``activity_coherence`` (which only covers the curated
	compliance DocTypes) by enforcing the same rule on *all* DocTypes that
	carry an ``activity`` field.
	"""
	if (
		getattr(frappe.flags, "in_install", False)
		or getattr(frappe.flags, "in_migrate", False)
		or getattr(frappe.flags, "in_patch", False)
		or getattr(frappe.flags, "in_import", False)
	):
		return
	if doc is None or frappe.session.user == "Guest":
		return
	doctype = getattr(doc, "doctype", None)
	if not doctype or doctype in _scope_exempt_doctypes():
		return
	try:
		meta = doc.meta
		if meta is None or getattr(meta, "istable", False):
			return
		if doc.docstatus == 2:
			return  # never block cancellation of legacy documents
		if not (meta.has_field("activity") or meta.get_table_fields()):
			return
	except Exception:
		return

	branch = (doc.get("branch") or "").strip() or None
	company = (doc.get("company") or "").strip() or None
	if not branch and not company:
		return

	def _check(activity: str | None, owner: str) -> None:
		activity = (activity or "").strip()
		if not activity:
			return
		try:
			if frappe.db.get_value("Activity", activity, "is_system"):
				return  # static_activity_guard owns is_system=1
		except Exception:
			pass
		if not _activity_assigned_to_doc_scope(activity, branch, company):
			frappe.throw(
				_("Activity {0} is not assigned to {1}.").format(
					activity, branch or company or _("(no scope)")
				),
				title=_("Activity Scope"),
			)

	if meta.has_field("activity"):
		_check(doc.get("activity"), doctype)

	for table_df in meta.get_table_fields():
		try:
			child_meta = frappe.get_meta(table_df.options)
		except Exception:
			continue
		if not child_meta.has_field("activity"):
			continue
		for row in doc.get(table_df.fieldname) or []:
			if getattr(row, "doctype", None) in _scope_exempt_doctypes():
				continue
			_check(row.get("activity"), row.doctype)
