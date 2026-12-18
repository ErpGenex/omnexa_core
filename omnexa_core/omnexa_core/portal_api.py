# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Whitelisted API for the Unified Portal Registry.

User-facing endpoints resolve the caller's own portals; admin endpoints
(list/create bindings) are gated to Access Manager roles.
"""

import frappe
from frappe import _
from frappe.utils import cint

from omnexa_core.omnexa_core.portal_registry import (
	default_portal,
	get_portal_or_404,
	portal_access_rows,
	portals_for_user,
)

ACCESS_MANAGER_ROLES = {"Administrator", "System Manager", "Access Manager"}


def _require_access_manager():
	if not (set(frappe.get_roles()) & ACCESS_MANAGER_ROLES):
		frappe.throw(_("Not permitted — Access Manager rights required."), frappe.PermissionError)


@frappe.whitelist()
def my_portals():
	"""Portals the current user can open (published only)."""
	return portals_for_user()


@frappe.whitelist()
def my_default_portal():
	return default_portal()


@frappe.whitelist()
def portal_detail(portal):
	"""Portal config for an authorized user."""
	return get_portal_or_404(portal)


# ------------------------------------------------------------ admin side


@frappe.whitelist()
def admin_list_portals():
	"""All portals incl. drafts — Access Manager only."""
	_require_access_manager()
	return frappe.get_all(
		"Portal",
		fields=["name", "portal_id", "title", "app", "portal_type", "status", "route", "engine", "version"],
		order_by="title",
	)


@frappe.whitelist()
def admin_list_access(portal=None):
	"""Portal Access bindings, optionally filtered by portal."""
	_require_access_manager()
	return portal_access_rows(portal or None)


@frappe.whitelist()
def admin_set_access(portal, role=None, user=None, is_default=0, name=None):
	"""Create or update a Portal Access binding."""
	_require_access_manager()
	values = {
		"portal": portal,
		"role": role or None,
		"user": user or None,
		"is_default": cint(is_default),
	}
	if name:
		doc = frappe.get_doc("Portal Access", name)
		doc.update(values)
		doc.save()
		return doc.name
	doc = frappe.get_doc({"doctype": "Portal Access", **values})
	doc.insert()
	return doc.name


@frappe.whitelist()
def admin_publish(portal):
	"""Mark a portal Published and stamp publish metadata."""
	_require_access_manager()
	doc = frappe.get_doc("Portal", portal)
	if doc.status == "Published":
		return {"portal": doc.name, "status": doc.status, "version": doc.version}
	doc.status = "Published"
	doc.version = (doc.version or 0) + 1
	doc.published_at = frappe.utils.now()
	doc.save()
	return {"portal": doc.name, "status": doc.status, "version": doc.version}
