# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import cint

from omnexa_core.omnexa_core.activity_labels import get_company_activity_info, get_companies_activity_map
from omnexa_core.omnexa_core.branch_access import (
	get_allowed_branches,
	get_default_branch,
	get_default_company,
	user_can_access_all_branches,
)

VIEW_ALL_BRANCHES = "__ALL__"
_COMPANY_KEY = "omnexa_view_company"
_BRANCH_KEY = "omnexa_view_branch"
_VIEW_ALL_KEY = "omnexa_view_all_branches"
_ADMIN_ACTIVITY_SCOPE_KEY = "omnexa_admin_activity_scope"
_ACTIVITY_KEY = "omnexa_view_activity"


def _set_user_default(key: str, value: str | None, user: str) -> None:
	frappe.defaults.set_user_default(key, value or "", user)
	if not value:
		frappe.defaults.clear_user_default(key, user)


def _get_user_default(key: str, user: str) -> str | None:
	value = frappe.defaults.get_user_default(key, user)
	return value or None


def get_view_context(user: str | None = None) -> dict:
	"""Active desk view scope (privileged users may set company/branch/all)."""
	user = user or frappe.session.user
	can_switch = user_can_access_all_branches(user)
	company = _get_user_default(_COMPANY_KEY, user) if can_switch else None
	branch = _get_user_default(_BRANCH_KEY, user) if can_switch else None
	view_all = cint(_get_user_default(_VIEW_ALL_KEY, user)) if can_switch else 0

	if not can_switch:
		company = get_default_company(user)
		branch = get_default_branch(company, user) if company else None
		view_all = 0
	elif not company:
		company = get_default_company(user)
	elif view_all:
		branch = VIEW_ALL_BRANCHES
	elif branch == VIEW_ALL_BRANCHES:
		view_all = 1

	activity_info = get_company_activity_info(company)
	from omnexa_core.omnexa_core.company_activity_utils import company_strict_activity_filtering_enabled

	selected_activity = _get_user_default(_ACTIVITY_KEY, user) if can_switch else None
	# Stale selections (activity unassigned from the current branch/company)
	# must not leak into the context.
	if selected_activity and not _activity_allowed_for_scope(selected_activity, company, branch, view_all):
		selected_activity = None

	branch_label = None
	if branch and branch != VIEW_ALL_BRANCHES:
		branch_label = frappe.db.get_value("Branch", branch, "branch_name") or branch
	selected_activity_label = None
	if selected_activity:
		selected_activity_label = (
			frappe.db.get_value("Activity", selected_activity, "activity_name_en") or selected_activity
		)

	return {
		"can_switch": can_switch,
		"company": company,
		"branch": branch if branch != VIEW_ALL_BRANCHES else None,
		"branch_label": branch_label,
		"view_all_branches": bool(view_all),
		"selected_activity": selected_activity,
		"selected_activity_label": selected_activity_label,
		"label": _context_label(company, branch, view_all),
		"activity": activity_info.get("activity"),
		"activity_raw": activity_info.get("activity_raw"),
		"activity_label": activity_info.get("label"),
		"strict_activity_menu_filtering": company_strict_activity_filtering_enabled(company),
		"can_set_activity_menu_scope": user_can_set_activity_menu_scope(user),
		"activity_menu_scope": get_activity_menu_scope(user),
	}


def _activity_allowed_for_scope(activity: str, company: str | None, branch: str | None, view_all: int) -> bool:
	"""True when ``activity`` is actively assigned to the current scope."""
	if not activity or not frappe.db.exists("Activity", activity):
		return False
	# Static/system activities (is_system=1) express apps — they belong to
	# Company/Branch settings only, never to operational filters.
	if frappe.db.get_value("Activity", activity, "is_system"):
		return False
	filters = {"activity": activity, "status": "Active"}
	if branch and branch != VIEW_ALL_BRANCHES:
		filters["branch"] = branch
	elif company:
		filters["company"] = company
	else:
		return True
	return bool(frappe.db.exists("Branch Activity", filters))


def _activities_for_scope(branch: str | None = None, company: str | None = None) -> list[dict]:
	"""Active activities assigned to a branch (or to any branch of the company).

	Returns dynamic activities (``is_system=0``) linked through ``Branch
	Activity`` — static/system activities stay inside Company/Branch settings.
	"""
	branch = (branch or "").strip()
	company = (company or "").strip()
	if not branch and not company:
		return []
	ba_filters = {"status": "Active"}
	if branch and branch != VIEW_ALL_BRANCHES:
		ba_filters["branch"] = branch
	elif company:
		ba_filters["company"] = company
	else:
		return []
	rows = frappe.get_all(
		"Branch Activity",
		filters=ba_filters,
		fields=["activity"],
	)
	activities = sorted({r.activity for r in rows if r.activity})
	if not activities:
		return []
	# Only dynamic activities (is_system=0) are user-facing filters —
	# static activities express apps and stay inside Company/Branch settings.
	out = frappe.get_all(
		"Activity",
		filters={"name": ["in", activities], "status": "Active", "is_system": 0},
		fields=["name", "activity_code", "activity_name_en", "activity_name_ar", "is_system"],
		order_by="activity_name_en asc",
	)
	for r in out:
		r["dynamic"] = 0 if cint(r.get("is_system")) else 1
	return out


def _context_label(company: str | None, branch: str | None, view_all: int) -> str:
	if view_all and company:
		return f"{company} · {_('All branches')}"
	if company and branch:
		branch_label = frappe.db.get_value("Branch", branch, "branch_name") or branch
		return f"{company} · {branch_label}"
	if company:
		return company
	return _("All companies")


def set_view_context(
	company: str | None = None,
	branch: str | None = None,
	view_all_branches: int | str | None = None,
	user: str | None = None,
) -> dict:
	user = user or frappe.session.user
	if not user_can_access_all_branches(user):
		frappe.throw(_("Only administrators can change company/branch view."), frappe.PermissionError)

	view_all = cint(view_all_branches)
	normalized_branch = (branch or "").strip()
	if normalized_branch in ("", VIEW_ALL_BRANCHES, "ALL", "all"):
		view_all = 1
		normalized_branch = ""

	if company and not frappe.db.exists("Company", company):
		frappe.throw(_("Company {0} not found").format(company))

	if view_all:
		if not company:
			frappe.throw(_("Select a company or choose All companies."))
		_set_user_default(_BRANCH_KEY, VIEW_ALL_BRANCHES, user)
		_set_user_default(_VIEW_ALL_KEY, "1", user)
		_set_user_default(_COMPANY_KEY, company, user)
	elif normalized_branch:
		if not frappe.db.exists("Branch", normalized_branch):
			frappe.throw(_("Branch {0} not found").format(normalized_branch))
		branch_company = frappe.db.get_value("Branch", normalized_branch, "company")
		if not branch_company:
			frappe.throw(_("Branch {0} not found").format(normalized_branch))
		if company and branch_company != company:
			frappe.throw(_("Branch {0} does not belong to company {1}.").format(normalized_branch, company))
		company = company or branch_company
		_set_user_default(_BRANCH_KEY, normalized_branch, user)
		_set_user_default(_VIEW_ALL_KEY, "0", user)
		_set_user_default(_COMPANY_KEY, company, user)
	elif company:
		_set_user_default(_COMPANY_KEY, company, user)
		_set_user_default(_BRANCH_KEY, VIEW_ALL_BRANCHES, user)
		_set_user_default(_VIEW_ALL_KEY, "1", user)
		view_all = 1
	else:
		_set_user_default(_COMPANY_KEY, None, user)
		_set_user_default(_BRANCH_KEY, None, user)
		_set_user_default(_VIEW_ALL_KEY, "0", user)

	# Activity filter is scope-bound — drop it when company/branch changes
	# leave it pointing at an unassigned activity.
	stored_activity = _get_user_default(_ACTIVITY_KEY, user)
	if stored_activity:
		probe = get_view_context(user)
		if not _activity_allowed_for_scope(
			stored_activity, probe.get("company"), probe.get("branch"),
			1 if probe.get("view_all_branches") else 0,
		):
			_set_user_default(_ACTIVITY_KEY, None, user)

	frappe.clear_cache(user=user)
	return get_view_context(user)


def get_effective_company(user: str | None = None) -> str | None:
	"""Company scope for list filters (navbar context or user default)."""
	return get_default_company(user)


def user_can_set_activity_menu_scope(user: str | None = None) -> bool:
	"""Menu filtering by activity is disabled — always False."""
	return False


def get_activity_menu_scope(user: str | None = None) -> str:
	"""Always ``all`` — side menus are not filtered by activity."""
	return "all"


def get_admin_activity_scope(user: str | None = None) -> str:
	"""Backward-compatible alias for get_activity_menu_scope."""
	return get_activity_menu_scope(user)


def set_activity_menu_scope(scope: str, user: str | None = None) -> str:
	"""No-op — menu filtering is disabled; always returns ``all``."""
	return "all"


def set_admin_activity_scope(scope: str, user: str | None = None) -> str:
	return set_activity_menu_scope(scope, user=user)


def get_effective_branch_list(user: str | None = None, company: str | None = None) -> list[str] | None:
	"""Branches allowed for list queries: None = unrestricted (all branches in scope)."""
	user = user or frappe.session.user
	company = company or get_effective_company(user)

	if user_can_access_all_branches(user):
		stored_company = frappe.defaults.get_user_default("omnexa_view_company", user)
		view_all = cint(frappe.defaults.get_user_default("omnexa_view_all_branches", user))
		stored_branch = frappe.defaults.get_user_default("omnexa_view_branch", user)
		if stored_branch and stored_branch not in ("__ALL__", "") and not frappe.db.exists("Branch", stored_branch):
			stored_branch = None
			view_all = 1

		if not stored_company and not view_all and not stored_branch:
			return None
		if view_all or (stored_branch in ("__ALL__", "")):
			if company:
				return frappe.get_all("Branch", filters={"company": company
	}, pluck="name") or []
			return None
		if stored_branch and stored_branch not in ("__ALL__", ""):
			branch_company = frappe.db.get_value("Branch", stored_branch, "company")
			if company and branch_company and branch_company != company:
				return frappe.get_all("Branch", filters={"company": company}, pluck="name") or []
			return [stored_branch]
		return None

	allowed = get_allowed_branches(user, company) or []
	if company:
		allowed = [
			b
			for b in allowed
			if frappe.db.get_value("Branch", b, "company") == company
		]
	return allowed


@frappe.whitelist()
def get_view_context_for_desk() -> dict:
	return get_view_context()


@frappe.whitelist()
def get_view_context_options() -> dict:
	user = frappe.session.user
	can_switch = user_can_access_all_branches(user)
	companies = frappe.get_all("Company", pluck="name", order_by="name asc")
	active_company = get_effective_company(user) or (companies[0] if companies else None)
	branches_by_company: dict[str, list[dict]] = {}
	if active_company:
		branches_by_company[active_company] = _branches_for_company(active_company)
	return {
		"can_switch": can_switch,
		"context": get_view_context(user),
		"companies": companies,
		"branches_by_company": branches_by_company,
		"company_activities": get_companies_activity_map(),
	}


def _branches_for_company(company: str) -> list[dict]:
	if not company or not frappe.db.exists("Company", company):
		return []
	return frappe.get_all(
		"Branch",
		filters={"company": company},
		fields=["name", "branch_name", "branch_code", "is_head_office"],
		order_by="is_head_office desc, branch_name asc",
	)


@frappe.whitelist()
def get_branches_for_company(company: str | None = None) -> list[dict]:
	company = (company or "").strip()
	if not company:
		return []
	if not user_can_access_all_branches():
		company = get_default_company() or company
	return _branches_for_company(company)


def get_boot_filter_options(user: str | None = None) -> dict:
	"""Lightweight company/activity list for desk navbar (no all-branches preload)."""
	user = user or frappe.session.user
	companies = frappe.get_all("Company", pluck="name", order_by="name asc")
	return {
		"companies": companies,
		"company_activities": get_companies_activity_map(),
		"context": get_view_context(user),
	}


@frappe.whitelist(methods=["POST"])
def set_desk_activity_menu_scope(scope: str) -> dict:
	"""company = filter menus to current company activity; all = show every vertical."""
	normalized = set_activity_menu_scope(scope)
	ctx = get_view_context()
	ctx["activity_menu_scope"] = normalized
	frappe.response["message"] = ctx
	return ctx


@frappe.whitelist()
def get_activities_for_branch(branch: str | None = None, company: str | None = None) -> list[dict]:
	"""Desk filter: activities assigned to a branch (or a whole company)."""
	if not user_can_access_all_branches():
		company = get_default_company() or company
		if branch:
			branch_company = frappe.db.get_value("Branch", branch, "company")
			if company and branch_company and branch_company != company:
				return []
	return _activities_for_scope(branch=branch, company=company)


@frappe.whitelist()
def search_activities_for_link(
	doctype: str | None = None,
	txt: str | None = None,
	searchfield: str | None = None,
	start: int = 0,
	page_length: int = 10,
	filters: str | dict | list | None = None,
	as_dict: bool = False,
	reference_doctype: str | None = None,
	ignore_user_permissions: bool = False,
) -> list[dict]:
	"""Link-field search for Activity filters, scoped to company/branch.

	Frappe's ``search_widget`` invokes custom search methods positionally as
	``(doctype, txt, searchfield, start, page_length, filters)`` and only
	forwards a fixed set of kwargs, so ``company``/``branch`` are read from
	``frappe.form_dict`` (they are sent by the report's ``get_query``).

	Returns ``[{value, description}]`` so it can be used as a Link control
	``get_query`` ``query`` method inside reports.
	"""
	company = frappe.form_dict.get("company") or None
	branch = frappe.form_dict.get("branch") or None
	if isinstance(filters, str):
		try:
			filters = json.loads(filters)
		except ValueError:
			filters = None
	if not user_can_access_all_branches():
		company = get_default_company() or company
		if branch:
			branch_company = frappe.db.get_value("Branch", branch, "company")
			if company and branch_company and branch_company != company:
				return []
	rows = _activities_for_scope(branch=branch, company=company)
	needle = (txt or "").strip().lower()
	out = []
	for r in rows:
		label = r.get("activity_name_en") or r.get("name")
		if needle and needle not in (r.get("name") or "").lower() and needle not in (label or "").lower():
			continue
		out.append({"value": r["name"], "description": label})
	return out


@frappe.whitelist(methods=["POST"])
def set_desk_activity(activity: str | None = None) -> dict:
	"""Persist the desk activity filter for the current company/branch scope."""
	user = frappe.session.user
	if not user_can_access_all_branches(user):
		frappe.throw(_("Only administrators can change the activity filter."), frappe.PermissionError)
	activity = (activity or "").strip()
	ctx = get_view_context(user)
	if activity:
		if not _activity_allowed_for_scope(
			activity, ctx.get("company"), ctx.get("branch"), 1 if ctx.get("view_all_branches") else 0
		):
			frappe.throw(_("Activity {0} is not assigned to the selected branch/company.").format(activity))
	_set_user_default(_ACTIVITY_KEY, activity or None, user)
	frappe.clear_cache(user=user)
	result = get_view_context(user)
	frappe.response["message"] = result
	return result


@frappe.whitelist(methods=["POST"])
def set_desk_view_context(
	company: str | None = None,
	branch: str | None = None,
	view_all_branches: int | str | None = None,
) -> dict:
	result = set_view_context(company=company, branch=branch, view_all_branches=view_all_branches)
	frappe.response["message"] = result
	return result


def apply_activity_filter_to_report(filters: dict) -> dict:
	"""Apply activity filter to report filters based on session context.
	
	This function automatically applies activity filtering to reports.
	It checks if the report has an activity filter and applies it based on
	current session context (selected activity from top-bar).
	"""
	# Get current view context
	ctx = get_view_context()
	
	# If activity filter is already set in report filters, use it
	if filters.get("activity"):
		return filters
	
	# If user has selected an activity in session, apply it
	if ctx.get("selected_activity"):
		filters["activity"] = ctx["selected_activity"]
	
	return filters
