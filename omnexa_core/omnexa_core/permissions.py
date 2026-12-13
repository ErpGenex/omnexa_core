# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

from __future__ import annotations

import frappe
from frappe.utils import get_table_name

from omnexa_core.omnexa_core.activity_pqc import activity_permission_query_conditions
from omnexa_core.omnexa_core.branch_access import permission_query_conditions_for_branch_field
from omnexa_core.omnexa_core.org_scope import ORG_UNSCOPED_MASTERS, scope_pqc


def global_branch_permission_query_conditions(user=None, doctype=None):
	"""Hook on '*' — branch/company + activity list filters for scoped DocTypes."""
	if not doctype:
		return ""

	if doctype in ORG_UNSCOPED_MASTERS:
		# Customer/Supplier/Item are shared masters — never org-scope them.
		return ""

	if doctype == "Activity":
		from omnexa_core.omnexa_core.static_activity_guard import activity_list_pqc

		return activity_list_pqc(user)

	activity_sql = activity_permission_query_conditions(user, doctype)
	if activity_sql == "1=0":
		return "1=0"

	from omnexa_core.omnexa_core.party_scope import party_scope_permission_query_conditions
	party_sql = party_scope_permission_query_conditions(doctype, user)
	if party_sql == "1=0":
		return "1=0"

	try:
		meta = frappe.get_meta(doctype)
	except Exception:
		return activity_sql
	if meta.has_field("branch"):
		branch_sql = permission_query_conditions_for_branch_field(doctype, user)
	elif meta.has_field("company"):
		branch_sql = permission_query_conditions_for_company_field(doctype, user)
	else:
		branch_sql = ""

	parts = [part for part in (branch_sql, activity_sql, scope_pqc(doctype, user)) if part]
	if not parts:
		return ""
	if len(parts) == 1:
		return parts[0]
	return " AND ".join(f"({part})" for part in parts)


def permission_query_conditions_for_company_field(doctype: str, user: str | None = None) -> str:
	"""SQL fragment when DocType has company but no branch (e.g. Employee before branch row)."""
	from omnexa_core.omnexa_core.session_context import get_effective_company

	user = user or frappe.session.user
	company = get_effective_company(user)
	if not company:
		return ""

	table = get_table_name(doctype, wrap_in_backticks=True)
	return f"{table}.`company` = {frappe.db.escape(company)}"
