"""Safe Workspace save helper.

``Workspace.on_update`` auto-exports the workspace JSON into the app that
owns its module whenever ``developer_mode`` is enabled. For workspaces whose
module belongs to the ``frappe`` app (Tools, Build, Users, Welcome Workspace,
Website, ...) that writes into ``apps/frappe`` — modifying upstream files,
which must never happen. This helper suppresses the export only for
frappe-owned modules; omnexa/erpgenex modules keep their file exports.
"""

from __future__ import annotations

import frappe


def module_owned_by_frappe(module: str | None) -> bool:
	if not module:
		return False
	module_app = getattr(frappe.local, "module_app", None) or {}
	app = module_app.get(frappe.scrub(module))
	if app is None:
		app = frappe.db.get_value("Module Def", module, "app_name")
	return app == "frappe"


def save_workspace(ws, **kwargs) -> object:
	"""``ws.save(**kwargs)`` without frappe-app file exports for frappe modules."""
	kwargs.setdefault("ignore_permissions", True)
	if not (getattr(ws, "public", 0) and module_owned_by_frappe(getattr(ws, "module", None))):
		return ws.save(**kwargs)
	prev = frappe.conf.get("developer_mode")
	frappe.conf["developer_mode"] = 0
	try:
		return ws.save(**kwargs)
	finally:
		frappe.conf["developer_mode"] = prev
