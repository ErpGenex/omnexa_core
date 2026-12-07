# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Activity-aware field/tab visibility rules.

``Activity Field Visibility`` rows declare that a field (or tab break)
on a DocType should be hidden or made read-only while a given Activity
is selected in the global navbar scope.
"""

from __future__ import annotations

import frappe
from frappe import _

_RULE_CACHE: dict[str, dict] = {}


def _activity_scope() -> str:
	"""Activity selected in the navbar view context (server-side)."""
	try:
		from omnexa_core.omnexa_core.session_context import get_view_context

		ctx = get_view_context() or {}
		return ctx.get("selected_activity") or ""
	except Exception:
		return ""


@frappe.whitelist()
def get_rules(doctype: str, activity: str | None = None) -> dict:
	"""Return ``{fieldname: "Hide"|"Read Only"}`` for a DocType under the
	current (or given) activity. Empty dict when no activity is selected."""
	if not doctype or not frappe.db.exists("DocType", doctype):
		return {}
	act = (activity or _activity_scope() or "").strip()
	if not act:
		return {}
	cache_key = f"{doctype}|{act}"
	if cache_key in _RULE_CACHE:
		return dict(_RULE_CACHE[cache_key])
	rules = {
		r.fieldname: r.action
		for r in frappe.get_all(
			"Activity Field Visibility",
			filters={"target_doctype": doctype, "target_activity": act},
			fields=["fieldname", "action"],
		)
	}
	_RULE_CACHE[cache_key] = rules
	return dict(rules)


@frappe.whitelist()
def list_rules(target_activity: str | None = None,
			   target_doctype: str | None = None) -> list[dict]:
	"""Management listing for the rules doctype UI / reports."""
	filters = {}
	if target_activity:
		filters["target_activity"] = target_activity
	if target_doctype:
		filters["target_doctype"] = target_doctype
	return frappe.get_all(
		"Activity Field Visibility",
		filters=filters,
		fields=["name", "target_activity", "target_doctype", "fieldname",
				"action", "notes", "modified"],
		order_by="target_doctype asc, fieldname asc",
		limit_page_length=0,
	)
