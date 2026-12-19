# Copyright (c) 2026, ErpGenEx
"""Sidebar freeze — pin the approved workspace layout so migrations never change it.

The snapshot in ``sidebar_snapshot.json`` captures every workspace's structural
fields (title, module, icon, public, is_hidden, parent_page, sequence_id,
for_user, roles). When the freeze is active:

* ``enforce_sidebar_snapshot()`` re-applies the snapshot (run at the end of
  ``omnexa_core.install.after_migrate``, after JSON fixture imports and patches).
* Sidebar-mutating sync functions check :func:`sidebar_freeze_active` and
  return early, so no migrate/``install-app`` on any device can drift the menu.

Disable per-site with ``omnexa_sidebar_freeze = 0`` in ``site_config.json``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import frappe

_SNAPSHOT_PATH = Path(__file__).resolve().parent / "sidebar_snapshot.json"

_STRUCT_FIELDS = (
	"title",
	"label",
	"module",
	"icon",
	"public",
	"is_hidden",
	"parent_page",
	"sequence_id",
	"for_user",
	"hide_custom",
)

_cache: dict[str, Any] | None = None


def _snapshot() -> dict[str, Any]:
	global _cache
	if _cache is None:
		try:
			_cache = json.loads(_SNAPSHOT_PATH.read_text(encoding="utf-8"))
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Omnexa: sidebar snapshot load")
			_cache = {"workspaces": {}}
	return _cache


def sidebar_freeze_active() -> bool:
	"""True when the approved sidebar layout must be preserved across migrations."""
	try:
		if frappe.conf.get("omnexa_sidebar_freeze") in (0, "0", False, "false"):
			return False
	except Exception:
		pass
	return True


def snapshot_entry(workspace_name: str) -> dict[str, Any] | None:
	return (_snapshot().get("workspaces") or {}).get(workspace_name)


def apply_snapshot_to_workspace(doc) -> bool:
	"""Set a Workspace document's structural fields from the snapshot (in memory)."""
	entry = snapshot_entry(getattr(doc, "name", "") or "")
	if not entry:
		return False
	changed = False
	for field in _STRUCT_FIELDS:
		if field not in entry:
			continue
		desired = entry[field]
		if field == "sequence_id" and desired is not None:
			desired = float(desired)
		current = doc.get(field)
		if current != desired and not (current in (None, "") and desired in (None, "")):
			doc.set(field, desired)
			changed = True
	return changed


def _enforce_roles(workspace_name: str, desired_roles: list[str]) -> bool:
	"""Align ``tabHas Role`` rows for a Workspace with the snapshot."""
	current = sorted(
		r.role
		for r in frappe.get_all(
			"Has Role",
			filters={"parent": workspace_name, "parenttype": "Workspace"},
			fields=["role"],
		)
		if r.role
	)
	desired = sorted(
		r
		for r in (desired_roles or [])
		if r and frappe.db.exists("Role", r)
	)
	if current == desired:
		return False
	frappe.db.delete("Has Role", {"parent": workspace_name, "parenttype": "Workspace"})
	for role in desired:
		frappe.get_doc(
			{
				"doctype": "Has Role",
				"parent": workspace_name,
				"parenttype": "Workspace",
				"parentfield": "roles",
				"role": role,
			}
		).insert(ignore_permissions=True)
	return True


def enforce_sidebar_snapshot(*, commit: bool = True) -> dict[str, Any]:
	"""Re-apply the frozen sidebar layout to every snapshotted workspace.

	Idempotent — only writes fields that actually differ. Safe to run on every
	migrate; it is the post-import safety net for fixture JSON drift.
	"""
	stats = {"checked": 0, "updated": [], "roles_updated": [], "missing": []}
	workspaces = _snapshot().get("workspaces") or {}
	for name, entry in workspaces.items():
		if not frappe.db.exists("Workspace", name):
			stats["missing"].append(name)
			continue
		stats["checked"] += 1
		updates: dict[str, Any] = {}
		for field in _STRUCT_FIELDS:
			if field not in entry:
				continue
			desired = entry[field]
			if field == "sequence_id" and desired is not None:
				desired = float(desired)
			current = frappe.db.get_value("Workspace", name, field)
			if current != desired and not (current in (None, "") and desired in (None, "")):
				updates[field] = desired
		if updates:
			frappe.db.set_value("Workspace", name, updates, update_modified=False)
			stats["updated"].append(name)
		if _enforce_roles(name, entry.get("roles") or []):
			stats["roles_updated"].append(name)
	if commit:
		frappe.db.commit()
	frappe.clear_cache(doctype="Workspace")
	return stats


@frappe.whitelist()
def enforce_sidebar_snapshot_api() -> dict[str, Any]:
	"""Manual re-apply of the frozen sidebar (System Manager)."""
	frappe.only_for("System Manager")
	return enforce_sidebar_snapshot()
