# Copyright (c) 2026, Omnexa and contributors
# License: MIT

"""Helpers for scoped whitelisted APIs."""

from __future__ import annotations

import frappe
from frappe import _

from omnexa_core.omnexa_core.branch_access import user_can_access_all_branches
from omnexa_core.omnexa_core.session_context import get_effective_branch_list, get_effective_company, get_view_context


def _user_company_scope(user: str) -> list[str] | None:
	"""Companies the user may access. None = unrestricted."""
	if user_can_access_all_branches(user):
		return None
	companies: set[str] = set()
	rows = frappe.get_all(
		"User Branch Access",
		filters={"user": user},
		fields=["company"],
		distinct=True,
	)
	companies.update(r.company for r in rows if r.company)
	effective = get_effective_company(user)
	if effective:
		companies.add(effective)
	if not companies:
		# single-company site fallback (mirrors session_context behaviour)
		cos = frappe.get_all("Company", pluck="name", limit=2)
		if len(cos) == 1:
			companies.add(cos[0])
	return sorted(companies) or None


def _assert_in_scope(user: str, company: str | None, branch: str | None) -> None:
	"""T2.4 — reject API scope params outside the caller's permitted scope.

	Without this, a crafted ``company``/``branch`` argument could widen
	``apply_scope_filters`` results beyond what the user's branch access allows.
	"""
	if company:
		allowed_companies = _user_company_scope(user)
		if allowed_companies is not None and company not in allowed_companies:
			frappe.throw(
				_("Company {0} is outside your permitted scope.").format(company),
				title=_("Scope"),
			)
	if branch:
		allowed_branches = get_effective_branch_list(user, company)
		if allowed_branches is not None and branch not in allowed_branches:
			frappe.throw(
				_("Branch {0} is outside your permitted scope.").format(branch),
				title=_("Scope"),
			)


def get_api_scope(company: str | None = None, branch: str | None = None, user: str | None = None) -> dict:
	user = user or frappe.session.user
	company = company or get_effective_company(user)
	_assert_in_scope(user, company, branch)
	branches = None if branch else get_effective_branch_list(user, company)
	return {
		"user": user,
		"company": company,
		"branch": branch,
		"branches": [branch] if branch else branches,
		"view": get_view_context(user),
	}


def apply_scope_filters(base_filters: dict | None, company: str | None = None, branch: str | None = None) -> dict:
	scope = get_api_scope(company=company, branch=branch)
	filters = dict(base_filters or {})
	if scope["company"]:
		filters["company"] = scope["company"]
	if scope["branch"]:
		filters["branch"] = scope["branch"]
	elif scope["branches"] is not None:
		if not scope["branches"]:
			filters["branch"] = ["in", []]
		elif len(scope["branches"]) == 1:
			filters["branch"] = scope["branches"][0]
		else:
			filters["branch"] = ["in", scope["branches"]]
	return filters
