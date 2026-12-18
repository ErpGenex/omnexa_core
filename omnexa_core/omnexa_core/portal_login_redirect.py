# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Post-login landing routing.

Priority order:
1. User's default ``Portal`` (Portal Access binding, engine-aware URL).
2. ``/app/dashboard`` when the user holds ``global_dashboard_access``.
3. Frappe default (``/app``).

Implemented via the ``redirect_after_login`` cache consumed by
``LoginManager.set_user_info`` in the same request — no Frappe changes.
"""

from __future__ import annotations

import frappe

from omnexa_core.omnexa_core.portal_registry import default_portal


def _portal_url(portal: dict) -> str:
	engine = (portal.get("engine") or "").strip()
	route = (portal.get("route") or portal.get("portal_id") or "").strip()
	name = portal.get("name") or portal.get("portal") or route
	if engine == "Public Shell":
		return f"/portal/{route}"
	# A real desk page/workspace wins for Desk Page portals; everything else
	# renders through the generic portal-view shell.
	if engine == "Desk Page" and route and (
		frappe.db.exists("Page", route) or frappe.db.exists("Workspace", route)
	):
		return f"/app/{route}"
	return f"/app/portal-view/{name}"


def on_login(login_manager=None) -> None:
	# on_login triggers run before make_session — the user is on the
	# login_manager, not yet on frappe.session.
	user = getattr(login_manager, "user", None) or frappe.session.user
	if not user or user == "Guest":
		return
	try:
		portal = default_portal(user)
		if portal:
			frappe.cache.hset("redirect_after_login", user, _portal_url(portal))
			return
		from omnexa_core.omnexa_core.dashboard_access_guard import has_global_dashboard_access

		if has_global_dashboard_access(user):
			frappe.cache.hset("redirect_after_login", user, "/app/dashboard")
	except Exception:
		frappe.log_error(frappe.get_traceback(), "portal login redirect failed")
