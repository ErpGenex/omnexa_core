# Copyright (c) 2026, ErpGenEx
"""Audit vertical workcenter readiness."""

from __future__ import annotations

import frappe

from omnexa_core.vertical_workcenter.registry import VERTICAL_WORKCENTER_REGISTRY


def audit_vertical_workcenters(include_context_check: bool = True) -> dict:
	installed = set(frappe.get_installed_apps() or [])
	rows = []
	complete = 0
	context_failures = []
	for entry in VERTICAL_WORKCENTER_REGISTRY:
		app = entry["app"]
		wc = entry["workcenter"]
		if entry.get("status") == "finance_group":
			continue
		inst = app in installed
		page_ok = bool(frappe.db.exists("Page", wc)) if inst else False
		if page_ok:
			complete += 1
		row = {
			"app": app,
			"slug": entry["slug"],
			"workcenter": wc,
			"route": f"/app/{wc
	}",
			"installed": inst,
			"page_exists": page_ok,
			"status": entry.get("status"),
			"tier": entry.get("tier"),
			"reference": bool(entry.get("reference"))
	}
		if include_context_check and inst:
			try:
				from omnexa_core.vertical_workcenter.context import get_workcenter_context

				ctx = get_workcenter_context(app=app)
				row["context_ok"] = True
				row["portal_count"] = ctx.get("portal_count")
				row["menu_sections"] = len(ctx.get("menu_sections") or [])
			except Exception as exc:  # noqa: BLE001 — audit must report, not raise
				row["context_ok"] = False
				row["context_error"] = str(exc)[:200]
				context_failures.append({"app": app, "error": row["context_error"]})
		rows.append(row)
	total = len([r for r in rows if r["installed"] and r["status"] != "finance_group"])
	score = round(complete / max(total, 1) * 100, 1)
	return {
		"ok": complete == total and not context_failures,
		"readiness_pct": score,
		"complete": complete,
		"total_installed": total,
		"context_failures": context_failures,
		"apps": rows
	}
