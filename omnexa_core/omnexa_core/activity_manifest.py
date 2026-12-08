# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Activity manifest sync — hybrid model (T1.2/T1.3).

Each activity-owning app may ship ``activity.json`` inside its inner
package directory (``frappe.get_app_path(app)``). This module upserts an
``Activity Manifest`` record (runtime, queryable) and keeps the canonical
``Activity`` record in sync. Wired to ``after_app_install`` and
``after_migrate``.
"""

from __future__ import annotations

import json
import os
from datetime import datetime

import frappe

MANIFEST_FILENAME = "activity.json"

_LIST_FIELDS = ("company_activities", "workspaces", "capabilities",
				"required_apps", "optional_apps", "shared_services")


def manifest_path(app_slug: str) -> str:
	return os.path.join(frappe.get_app_path(app_slug), MANIFEST_FILENAME)


def load_manifest(app_slug: str) -> dict | None:
	path = manifest_path(app_slug)
	if not os.path.isfile(path):
		return None
	try:
		with open(path, encoding="utf-8") as fh:
			data = json.load(fh)
	except (OSError, ValueError):
		frappe.log_error(frappe.get_traceback(), f"activity.json parse failed: {app_slug}")
		return None
	return data if isinstance(data, dict) else None


def _json_list(value) -> str:
	if isinstance(value, str):
		return value
	return json.dumps(value or [], ensure_ascii=False)


def _upsert_activity(data: dict, app_slug: str) -> str | None:
	code = (data.get("activity_code") or "").strip().lower().replace(" ", "_")
	if not code:
		return None
	values = {
		"activity_name_en": data.get("activity_name_en") or code.title(),
		"activity_name_ar": data.get("activity_name_ar"),
		"app_slug": app_slug,
		"module": data.get("module"),
		"sector": data.get("business_sector") or data.get("parent_category"),
		"icon": data.get("icon"),
		"color": data.get("color"),
		"status": "Active" if data.get("enabled", True) else "Suspended",
	}
	if frappe.db.exists("Activity", code):
		doc = frappe.get_doc("Activity", code)
		changed = False
		for key, val in values.items():
			if val and not doc.get(key):
				doc.set(key, val)
				changed = True
		# Manifest-synced activities are app-bound → static/system. They express
		# installed apps and must stay out of dynamic pickers/filters.
		if not doc.is_system:
			doc.is_system = 1
			changed = True
		if changed:
			doc.save(ignore_permissions=True)
	else:
		# App-bound activity seeded from an app manifest → static/system.
		values["is_system"] = 1
		doc = frappe.get_doc({"doctype": "Activity", "activity_code": code, **values})
		doc.insert(ignore_permissions=True)
	return code


def sync_app_manifest(app_slug: str) -> bool:
	"""Sync a single app's activity.json → Activity + Activity Manifest."""
	if not app_slug or app_slug == "frappe":
		return False
	data = load_manifest(app_slug)
	if not data:
		return False
	try:
		activity_code = _upsert_activity(data, app_slug)
		name = frappe.db.get_value("Activity Manifest", {"app_slug": app_slug}, "name")
		doc = frappe.get_doc("Activity Manifest", name) if name else frappe.new_doc("Activity Manifest")
		doc.update({
			"activity": activity_code or data.get("activity_code"),
			"app_slug": app_slug,
			"version": str(data.get("version") or "1.0.0"),
			"status": "Active" if data.get("enabled", True) else "Disabled",
			"parent_category": data.get("parent_category"),
			"business_sector": data.get("business_sector"),
			"sidebar_sector": data.get("sidebar_sector"),
			"uninstall_group": data.get("uninstall_group"),
			"data_retention_policy": data.get("data_retention_policy") or "archive",
			"manifest_json": json.dumps(data, ensure_ascii=False, indent=1),
			"last_synced_on": datetime.now(),
		})
		for field in _LIST_FIELDS:
			if data.get(field) is not None:
				doc.set(field, _json_list(data.get(field)))
		if doc.is_new():
			doc.insert(ignore_permissions=True)
		else:
			doc.save(ignore_permissions=True)
		return True
	except Exception:
		frappe.log_error(frappe.get_traceback(), f"activity manifest sync failed: {app_slug}")
		return False


def sync_activity_manifests(app_slug: str | None = None) -> int:
	"""Sync manifests for one app or all installed apps. Returns synced count."""
	apps = [app_slug] if app_slug else list(frappe.get_installed_apps())
	count = 0
	for app in apps:
		try:
			if sync_app_manifest(app):
				count += 1
		except Exception:
			frappe.log_error(frappe.get_traceback(), f"activity manifest sync crashed: {app}")
	return count
