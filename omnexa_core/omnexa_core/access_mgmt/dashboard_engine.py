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

	if wtype == "schedule":
		cfg = _cfg(widget)
		limit = cint(widget.limit) or 50
		return _run_schedule_widget(widget, cfg, user, limit)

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


_SCHEDULE_PARTY_CANDIDATES = ("customer", "student", "patient", "lead", "appointment", "guest")
_SCHEDULE_EXCLUDED = {"company", "branch", "activity", "linked_doctype", "owner", "modified_by", "docstatus"}


def _party_field_for(doctype, cfg_map):
	"""Resolve the party Link field for a schedule doctype."""
	if cfg_map and cfg_map.get(doctype):
		return cfg_map[doctype]
	fields = frappe.get_all(
		"DocField",
		filters={"parent": doctype, "fieldtype": "Link"},
		fields=["fieldname"],
	)
	names = {f.fieldname for f in fields}
	for cand in _SCHEDULE_PARTY_CANDIDATES:
		if cand in names:
			return cand
	for n in sorted(names):
		if n not in _SCHEDULE_EXCLUDED:
			return n
	return None


def _run_schedule_widget(widget, cfg, user, limit):
	"""Unified schedule aggregation (T2.14): read-only merge of per-activity
	schedule doctypes. Each doctype is still gated by has_permission."""
	doctypes = cfg.get("schedule_doctypes") or []
	if not doctypes:
		return None
	date_mode = (cfg.get("date") or "today").lower()
	party_map = cfg.get("party_fields") or {}
	from frappe.utils import nowdate, add_days

	if date_mode == "today":
		day = nowdate()
	elif date_mode == "upcoming":
		day = add_days(nowdate(), -30)  # rolling month incl. today
	elif date_mode == "all":
		day = None
	else:
		day = date_mode  # explicit YYYY-MM-DD

	rows = []
	for dt in doctypes:
		if not frappe.db.exists("DocType", dt):
			continue
		if not frappe.has_permission(dt, "read", user=user):
			continue
		meta = frappe.get_meta(dt)
		has_slot = meta.get_field("slot_start") is not None
		has_sdate = meta.get_field("schedule_date") is not None
		party = _party_field_for(dt, party_map)
		fields = ["name"]
		for f in ("schedule_date", "slot_start", "slot_end", "status", "schedule_type", "activity", "company", "branch", party):
			if f and f not in fields and meta.get_field(f):
				fields.append(f)
		conds = {}
		if day and has_sdate:
			conds["schedule_date"] = day
		elif day and has_slot:
			conds["slot_start"] = ["between", [f"{day} 00:00:00", f"{day} 23:59:59"]]
		order = "slot_start asc" if has_slot else "schedule_date asc, name asc"
		for r in frappe.get_list(dt, filters=conds or None, fields=fields, order_by=order, limit_page_length=limit):
			rows.append(
				{
					"doctype": dt,
					"name": r.name,
					"party": r.get(party) if party else None,
					"party_field": party,
					"schedule_date": str(r.get("schedule_date") or ""),
					"slot_start": str(r.get("slot_start") or ""),
					"slot_end": str(r.get("slot_end") or ""),
					"status": r.get("status"),
					"schedule_type": r.get("schedule_type"),
					"activity": r.get("activity"),
				}
			)
	rows.sort(key=lambda r: (r["slot_start"] or r["schedule_date"], r["name"]))
	return {
		"type": "schedule",
		"schedule": True,
		"title": widget.title,
		"title_ar": widget.title_ar,
		"color": widget.color,
		"date": day or date_mode,
		"columns": ["doctype", "name", "party", "schedule_date", "slot_start", "slot_end", "schedule_type", "status", "activity"],
		"rows": rows[:limit],
	}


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
		payload[
			{"kpi": "kpis", "chart": "charts", "table": "tables", "schedule": "tables", "shortcuts": "shortcuts"}[t]
		].append(result)
	return payload
