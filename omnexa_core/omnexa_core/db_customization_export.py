# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Export DB-only customizations (Custom Fields, Property Setters,
Client Scripts, Workflows, custom DocTypes, custom Print Formats,
Notifications, Reports) to JSON so they are reproducible outside the
database. Run per site:

    bench --site <site> execute \\
        omnexa_core.omnexa_core.db_customization_export.export_all \\
        --kwargs '{"out_dir": "/path/to/export"}'
"""

from __future__ import annotations

import json
import os

import frappe

EXPORT_DOCTYPES = [
	("Custom Field", {}),
	("Property Setter", {}),
	("Client Script", {}),
	("Workflow", {}),
	("Workflow State", {}),
	("Workflow Action Master", {}),
	("Workflow Action", {}),
	("Workflow Document State", {}),
	("Print Format", {"custom": 1}),
	("Custom HTML Block", {}),
	("Custom DocPerm", {}),
	("Module Onboarding", {"custom": 1}),
	("Onboarding Step", {"custom": 1}),
	("Notification", {}),
	("Report", {"custom": 1}),
	("Page", {"custom": 1}),
	("Dashboard", {"custom": 1}),
	("Dashboard Chart", {"custom": 1}),
	("Number Card", {"custom": 1}),
	("Workspace", {}),
	("Workspace Shortcut", {}),
	("Workspace Link", {}),
	("Workspace Chart", {}),
	("Workspace Quick List", {}),
	("Workspace Number Card", {}),
	("Workspace Custom Block", {}),
]

CUSTOM_DOCTYPE_FILTER = {"custom": 1}


def _safe_filename(name: str) -> str:
	return "".join(c if c not in '/\\:*?"<>|' else "_" for c in name)


def _dump(doc, path):
	data = doc.as_dict()
	for key in ("creation", "modified", "owner", "modified_by", "idx"):
		data.pop(key, None)
	with open(path, "w", encoding="utf-8") as fh:
		json.dump(data, fh, ensure_ascii=False, indent=1, default=str)


def export_all(out_dir: str | None = None) -> dict:
	out_dir = out_dir or os.path.join(
		frappe.get_site_path("..", "..", "Docs", "db_only_export", frappe.local.site)
	)
	os.makedirs(out_dir, exist_ok=True)
	summary = {}

	for doctype, filters in EXPORT_DOCTYPES:
		if not frappe.db.table_exists(doctype):
			continue
		try:
			names = frappe.get_all(doctype, filters=filters, pluck="name")
		except Exception:
			try:
				names = frappe.get_all(doctype, pluck="name")
			except Exception:
				continue
		if not names:
			continue
		dirpath = os.path.join(out_dir, doctype.replace(" ", "_"))
		os.makedirs(dirpath, exist_ok=True)
		count = 0
		failures = []
		for name in names:
			try:
				_dump(
					frappe.get_doc(doctype, name),
					os.path.join(dirpath, f"{_safe_filename(name)}.json"),
				)
				count += 1
			except Exception as exc:
				failures.append(f"{name}: {exc}")
		summary[doctype] = {"total": len(names), "exported": count, "failed": failures[:20]}

	# custom DocTypes (custom=1) — schema-level
	custom_dt = frappe.get_all("DocType", filters=CUSTOM_DOCTYPE_FILTER, pluck="name")
	if custom_dt:
		dirpath = os.path.join(out_dir, "DocType_custom")
		os.makedirs(dirpath, exist_ok=True)
		count = 0
		for name in custom_dt:
			try:
				_dump(
					frappe.get_doc("DocType", name),
					os.path.join(dirpath, f"{_safe_filename(name)}.json"),
				)
				count += 1
			except Exception as exc:
				frappe.log_error(f"db export DocType/{name}: {exc}"[:140])
		summary["DocType(custom)"] = {"total": len(custom_dt), "exported": count}

	with open(os.path.join(out_dir, "_summary.json"), "w", encoding="utf-8") as fh:
		json.dump(summary, fh, ensure_ascii=False, indent=1)
	frappe.db.commit()
	return {"out_dir": out_dir, "summary": summary}
