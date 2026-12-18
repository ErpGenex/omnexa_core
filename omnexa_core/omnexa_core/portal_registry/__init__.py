# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Unified Portal Registry — resolves which portals a user can access.

Backed by the ``Portal`` and ``Portal Access`` DocTypes. This is the
single source of truth for portal↔principal bindings across all
verticals; the runtime engines (desk page, public shell, multi-portal)
consume it instead of hardcoded role maps.
"""

from __future__ import annotations

import frappe
from frappe import _


def _user_roles(user: str) -> set[str]:
	return set(
		frappe.get_all(
			"Has Role",
			filters={"parent": user, "parenttype": "User"},
			pluck="role",
		)
	)


def portal_access_rows(portal: str | None = None):
	"""All Portal Access bindings, optionally for one portal."""
	filters = {"portal": portal} if portal else {}
	return frappe.get_all(
		"Portal Access",
		filters=filters,
		fields=["name", "portal", "role", "user", "is_default", "priority"],
	)


def portals_for_user(user: str | None = None, include_unpublished: bool = False) -> list[dict]:
	"""Published portals the user may open, via role or direct user binding."""
	user = user or frappe.session.user
	if not user or user == "Guest":
		return []

	roles = _user_roles(user)
	portals = {}
	for row in portal_access_rows():
		if row.role and row.role not in roles:
			continue
		if row.user and row.user != user:
			continue
		portals.setdefault(row.portal, {"portal": row.portal, "is_default": 0, "priority": row.priority or 0})
		if row.is_default:
			portals[row.portal]["is_default"] = 1

	if not portals:
		return []

	filters = {"name": ["in", list(portals)]}
	if not include_unpublished:
		filters["status"] = "Published"
	docs = frappe.get_all(
		"Portal",
		filters=filters,
		fields=["name", "portal_id", "title", "title_ar", "app", "portal_type", "status", "route", "engine", "version"],
	)
	for d in docs:
		d["portal"] = d["name"]
		d.update({"is_default": portals[d.name]["is_default"], "priority": portals[d.name]["priority"]})
	return sorted(docs, key=lambda d: (-d["is_default"], -d["priority"], d["title"] or d["name"]))


def default_portal(user: str | None = None) -> dict | None:
	"""The user's default portal, if any binding marks one."""
	items = portals_for_user(user)
	for item in items:
		if item.get("is_default"):
			return item
	return items[0] if items else None


def user_can_access_portal(user: str, portal: str) -> bool:
	portal = frappe.db.get_value("Portal", portal, "name")
	if not portal:
		return False
	if frappe.db.get_value("Portal", portal, "status") != "Published":
		return False
	return any(p["portal"] == portal for p in portals_for_user(user))


def resolve_portal(portal: str) -> str | None:
	"""Resolve a portal identifier (name, route, or portal_id) to its name."""
	name = frappe.db.get_value("Portal", portal, "name")
	if name:
		return name
	for field in ("route", "portal_id"):
		name = frappe.db.get_value("Portal", {field: portal}, "name")
		if name:
			return name
	return None


def get_portal_or_404(portal: str, user: str | None = None) -> dict:
	"""Portal detail for an authorized user; throws PermissionError otherwise."""
	user = user or frappe.session.user
	name = resolve_portal(portal)
	if not name:
		frappe.throw(_("Portal {0} not found.").format(portal), frappe.DoesNotExistError)
	if user != "Administrator" and not user_can_access_portal(user, name):
		frappe.throw(_("You do not have access to this portal."), frappe.PermissionError)
	doc = frappe.get_doc("Portal", name)
	return {
		"name": doc.name,
		"portal_id": doc.portal_id,
		"title": doc.title,
		"title_ar": doc.title_ar,
		"app": doc.app,
		"portal_type": doc.portal_type,
		"status": doc.status,
		"route": doc.route,
		"engine": doc.engine,
		"version": doc.version,
		"config": frappe.parse_json(doc.config) if doc.config else {},
	}
