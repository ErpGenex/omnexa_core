# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Default GL account resolution for org dimensions (Activity / Project).

Both ``Activity`` and ``Project`` carry ``default_income_account``,
``default_expense_account`` and ``default_cogs_account`` (Link → GL Account).
Resolution precedence: **Project overrides Activity** — a project-scoped
transaction uses the project's accounts when set, falling back to the
activity's, then to nothing (caller falls back to company defaults).
"""

from __future__ import annotations

import frappe
from frappe import _

_ACCOUNT_FIELDS = (
	"default_income_account",
	"default_expense_account",
	"default_cogs_account",
)

_RESULT_KEYS = {
	"default_income_account": "income_account",
	"default_expense_account": "expense_account",
	"default_cogs_account": "cogs_account",
}


def _accounts_for(doctype: str, name: str | None) -> dict:
	if not name or not frappe.db.exists(doctype, name):
		return {}
	row = frappe.db.get_value(doctype, name, list(_ACCOUNT_FIELDS), as_dict=True) or {}
	return {k: row.get(k) for k in _ACCOUNT_FIELDS if row.get(k)}


def resolve_dimension_accounts(
	activity: str | None = None,
	project: str | None = None,
	company: str | None = None,
) -> dict:
	"""Merged default accounts: project wins over activity per field."""
	merged: dict = {}
	for src in (_accounts_for("Activity", activity), _accounts_for("Project", project)):
		for field, account in src.items():
			merged[_RESULT_KEYS[field]] = account
	return {
		"activity": activity,
		"project": project,
		"company": company,
		"accounts": merged,
		"source": "project" if project and _accounts_for("Project", project) else ("activity" if activity else "none"),
	}


@frappe.whitelist()
def get_dimension_default_accounts(
	activity: str | None = None,
	project: str | None = None,
	company: str | None = None,
) -> dict:
	"""API: default accounts for a transaction's activity/project dimensions."""
	return resolve_dimension_accounts(activity=activity, project=project, company=company)
