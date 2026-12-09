# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Central organizational-context enforcement for all desk reports.

The global header (Company / Branch / Activity) is the ONLY place where the
organizational scope may be changed.  This module wraps the two whitelisted
report entry points — ``frappe.desk.query_report.run`` and
``frappe.desk.query_report.export_query`` — and rewrites the org-related
filter values (``company``, ``branch``, ``activity``) from the server-side
session context, so client-supplied values can never widen the scope.

Only filter fieldnames actually defined on the Report document are touched;
reports without organizational filters are unaffected.
"""

from __future__ import annotations

import json

import frappe
from frappe.utils import cint, sbool

from frappe.desk.query_report import export_query as _orig_export_query
from frappe.desk.query_report import get_report_doc

from omnexa_core.omnexa_core.report_link_titles import (
	query_report_run_with_link_titles as _orig_run,
)

ORG_FIELDNAMES = ("company", "branch", "activity")

_org_keys_cache: dict[str, tuple[str, ...]] = {}


def _org_filter_keys(report_name: str) -> tuple[str, ...]:
    """Org-context fieldnames declared in the Report's own filter definition."""
    if report_name in _org_keys_cache:
        return _org_keys_cache[report_name]
    keys: tuple[str, ...] = ()
    try:
        report = get_report_doc(report_name)
        raw = report.get("filters")
        if isinstance(raw, str):
            raw = json.loads(raw or "[]")
        declared = set()
        for f in raw or []:
            # Report.filters is a child table (Report Filter docs) on this
            # version; older/serialized forms are dicts inside a JSON string.
            name = f.get("fieldname") if isinstance(f, dict) else getattr(f, "fieldname", None)
            if name:
                declared.add(str(name).strip().lower())
        keys = tuple(k for k in ORG_FIELDNAMES if k in declared)
    except Exception:
        keys = ()
    _org_keys_cache[report_name] = keys
    return keys


def _enforced_org_values() -> dict[str, str]:
    """Server-side org scope derived exclusively from the session context."""
    from omnexa_core.omnexa_core.session_context import get_view_context

    ctx = get_view_context() or {}
    company = ctx.get("company") or ""
    if not company:
        return {}
    if ctx.get("view_all_branches"):
        branch = ""
    else:
        branch = ctx.get("branch") or ""
    activity = ctx.get("selected_activity") or ""
    return {"company": company, "branch": branch, "activity": activity}


def _coerce_filters(filters):
    if filters is None:
        return {}
    if isinstance(filters, str):
        try:
            filters = json.loads(filters)
        except ValueError:
            return {}
    if isinstance(filters, frappe._dict):
        return dict(filters)
    if isinstance(filters, dict):
        return dict(filters)
    # list/tuple of values is not a mapping we can safely rewrite
    return {}


def _apply_org_scope(report_name: str, filters):
    """Force org filter values to the session context for this report."""
    if filters is not None and not isinstance(filters, (str, dict, frappe._dict)):
        # list/tuple filters cannot be safely rewritten — pass through untouched
        return filters
    data = _coerce_filters(filters)
    if filters and not data:
        # unparseable payload — never silently drop the caller's filters
        return filters
    keys = _org_filter_keys(report_name)
    if not keys:
        return data
    enforced = _enforced_org_values()
    if not enforced:
        return data
    for key in keys:
        if key == "company":
            # Never let the client pick a company outside the session scope.
            data[key] = enforced["company"]
        elif key == "branch":
            # "" = authorized scope is all branches (or none selected).
            data[key] = enforced["branch"]
        elif key == "activity":
            data[key] = enforced["activity"]
    return data


def _sanitize_for_run(report_name: str, filters, are_default_filters) -> tuple[object, object]:
    """Return ``(filters, are_default_filters)`` with org scope enforced.

    Reports that define ``custom_filters`` have them substituted inside
    ``_run`` *after* our wrapper runs, so the org scope must be merged into
    the stored custom filters and passed explicitly instead.
    """
    if sbool(are_default_filters):
        try:
            report = get_report_doc(report_name)
            custom = report.get("custom_filters")
        except Exception:
            custom = None
        if custom:
            base = custom if isinstance(custom, dict) else _coerce_filters(custom)
            return _apply_org_scope(report_name, base), False
    return _apply_org_scope(report_name, filters), are_default_filters


@frappe.whitelist()
def run(
	report_name,
	filters=None,
	user=None,
	ignore_prepared_report=False,
	custom_columns=None,
	is_tree=False,
	parent_field=None,
	are_default_filters=True,
):
	filters, are_default_filters = _sanitize_for_run(report_name, filters, are_default_filters)
	return _orig_run(
		report_name=report_name,
		filters=filters,
		user=user,
		ignore_prepared_report=ignore_prepared_report,
		custom_columns=custom_columns,
		is_tree=is_tree,
		parent_field=parent_field,
		are_default_filters=are_default_filters,
	)


@frappe.whitelist()
def export_query():
	"""Sanitize org filters before delegating to the stock exporter.

    ``_export_query`` re-reads ``frappe.local.form_dict`` and calls the
    module-level ``run`` directly, so the whitelisted ``run`` override does
    not apply there — the form dict itself must be rewritten.  Both
    ``filters`` (used for execution) and ``applied_filters`` (shown in the
    exported file header / filename) are updated so the export reflects the
    same enforced context as the screen.
    """
	form_dict = frappe.local.form_dict
	report_name = form_dict.get("report_name")
	if report_name:
		org_keys = _org_filter_keys(report_name)
		for key in ("filters", "applied_filters"):
			raw = form_dict.get(key)
			if not raw:
				continue
			try:
				parsed = json.loads(raw) if isinstance(raw, str) else raw
			except (ValueError, TypeError):
				continue
			if isinstance(parsed, dict):
				form_dict[key] = json.dumps(_apply_org_scope(report_name, parsed))
		if org_keys:
			# Enforced Company/Branch/Activity must always appear in the
			# exported file header, not only when the user opts in.
			form_dict["include_filters"] = 1
	return _orig_export_query()
