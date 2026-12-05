# Copyright (c) 2026, Omnexa and contributors
# License: See license.txt

"""Dynamic Dashboard engine (UP-5).

Resolves `Dynamic Dashboard` documents matching a user's roles
(+ optional company/activity scope) and executes each `Dashboard
Widget` into a unified JSON payload:

    {"kpis": [...], "charts": [...], "tables": [...], "shortcuts": [...]}

Widget `query_config` JSON schema:

    {
      "doctype": "Journal Entry",          # required for data widgets
      "filters": {"company": "..."},       # optional static filters
      "fields": ["name", "grand_total"],   # table widgets
      "aggregate": "Count|Sum|Avg",        # number card / chart measure
      "value_field": "grand_total",        # for Sum/Avg
      "group_by": "posting_date",          # charts
      "order_by": "modified desc",
      "limit": 20
    }

Every data widget is gated by `frappe.has_permission(doctype, "read",
user=...)` — the engine never bypasses DocPerm.
"""

import json

import frappe
from frappe.utils import cint, flt

from omnexa_core.omnexa_core.access_mgmt.permission_matrix import user_roles


def _cfg(widget):
	try:
		return json.loads(widget.query_config or "{}")
	except Exception:
		return {}


def _filters(widget):
	cfg = _cfg(widget)
	filters = dict(cfg.get("filters") or {})
	try:
		filters.update(json.loads(widget.filters_json or "{}"))
	except Exception:
		pass
	return filters


def _dashboard_for(user):
	"""Pick the best Dynamic Dashboard for a user: role match first,
	then company/activity scoped, preferring is_default."""
	roles = set(user_roles(user))
	try:
		company = frappe.defaults.get_user_default("Company")
	except Exception:
		company = None

	candidates = frappe.get_all(
		"Dynamic Dashboard",
		fields=["name", "role", "company", "activity", "is_default"],
	)
	scored = []
	for d in candidates:
		score = 0
		if d.role and d.role in roles:
			score += 4
		if d.company and company and d.company == company:
			score += 2
		if d.is_default:
			score += 1
		if score:
			scored.append((score, d))
	if not scored:
		return None
	scored.sort(key=lambda x: -x[0])
	return frappe.get_doc("Dynamic Dashboard", scored[0][1].name)


def _run_widget(widget, user):
	"""Execute one widget → normalized dict or None if not permitted."""
	cfg = _cfg(widget)
	doctype = widget.target_doctype or cfg.get("doctype")
	wtype = (widget.widget_type or "").lower()

	if wtype == "shortcut list":
		links = (cfg.get("links") or [])[: cint(widget.limit) or 10]
		return {
			"type": "shortcuts",
			"title": widget.title,
			"title_ar": widget.title_ar,
			"color": widget.color,
			"links": links,
		}

	if not doctype or not frappe.db.exists("DocType", doctype):
		return None
	if not frappe.has_permission(doctype, "read", user=user):
		return None

	filters = _filters(widget)
	limit = cint(widget.limit) or 20

	if wtype == "number card":
		agg = (widget.aggregate or cfg.get("aggregate") or "Count").lower()
		if agg == "count":
			value = frappe.db.count(doctype, filters=filters)
		else:
			field = widget.value_field or cfg.get("value_field")
			if not field:
				return None
			rows = frappe.get_all(
				doctype, filters=filters, fields=[f"{agg}(`{field}`) as v"], limit=1
			)
			value = flt(rows[0].v) if rows else 0
		return {
			"type": "kpi",
			"title": widget.title,
			"title_ar": widget.title_ar,
			"color": widget.color,
			"value": value,
			"aggregate": agg,
		}

	if wtype in ("bar chart", "line chart", "pie chart"):
		group_by = widget.group_by or cfg.get("group_by")
		if not group_by:
			return None
		fields = [f"`{group_by}` as label", "count(*) as value"]
		rows = frappe.get_all(
			doctype,
			filters=filters,
			fields=fields,
			group_by=group_by,
			order_by="value desc",
			limit_page_length=limit,
		)
		return {
			"type": "chart",
			"chart_type": (widget.chart_type or "Bar").lower(),
			"title": widget.title,
			"title_ar": widget.title_ar,
			"color": widget.color,
			"labels": [r.label for r in rows],
			"values": [r.value for r in rows],
		}

	if wtype == "table":
		fields = cfg.get("fields") or ["name", "modified"]
		rows = frappe.get_list(
			doctype,
			filters=filters,
			fields=fields,
			order_by=cfg.get("order_by") or "modified desc",
			limit_page_length=limit,
		)
		return {
			"type": "table",
			"title": widget.title,
			"title_ar": widget.title_ar,
			"color": widget.color,
			"doctype": doctype,
			"columns": fields,
			"rows": rows,
		}

	return None


def dashboard_for_user(user, company=None, activity=None):
	"""Return unified dashboard JSON for `user`."""
	doc = _dashboard_for(user)
	payload = {"kpis": [], "charts": [], "tables": [], "shortcuts": [], "dashboard": None}
	if not doc:
		return payload

	payload["dashboard"] = doc.dashboard_name
	widgets = sorted(doc.widgets or [], key=lambda w: cint(w.order))
	for w in widgets:
		try:
			result = _run_widget(w, user)
		except Exception:
			frappe.log_error(title=f"Dashboard widget failed: {doc.name}/{w.title}")
			continue
		if not result:
			continue
		t = result.pop("type")
		payload[{"kpi": "kpis", "chart": "charts", "table": "tables", "shortcuts": "shortcuts"}[t]].append(result)
	return payload
