# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Whitelisted API for the Unified Portal Registry.

User-facing endpoints resolve the caller's own portals; admin endpoints
(list/create bindings) are gated to Access Manager roles.
"""

import frappe
from frappe import _
from frappe.utils import cint

from omnexa_core.omnexa_core.access_mgmt import change_log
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
		before = {k: doc.get(k) for k in values}
		doc.update(values)
		doc.save()
		change_log.log_change("set_portal_access", "Portal Access", doc.name, before, values)
		return doc.name
	doc = frappe.get_doc({"doctype": "Portal Access", **values})
	doc.insert()
	change_log.log_change("set_portal_access", "Portal Access", doc.name, after=values)
	return doc.name


@frappe.whitelist()
def admin_publish(portal, release_notes=None):
	"""Publish a portal: bump version, snapshot config into Portal Version,
	and supersede the previous published snapshot (rollback source)."""
	_require_access_manager()
	doc = frappe.get_doc("Portal", portal)
	if doc.status == "Published":
		return {"portal": doc.name, "status": doc.status, "version": doc.version}

	# supersede previous published snapshot
	for v in frappe.get_all(
		"Portal Version",
		filters={"portal": doc.name, "status": "Published"},
		pluck="name",
	):
		vdoc = frappe.get_doc("Portal Version", v)
		vdoc.status = "Superseded"
		vdoc.save(ignore_permissions=True)

	doc.status = "Published"
	doc.version = (doc.version or 0) + 1
	doc.published_at = frappe.utils.now()
	doc.save()

	frappe.get_doc(
		{
			"doctype": "Portal Version",
			"portal": doc.name,
			"version": doc.version,
			"status": "Published",
			"published_by": frappe.session.user,
			"published_at": doc.published_at,
			"config_snapshot": doc.config or "{}",
			"release_notes": release_notes or "",
		}
	).insert(ignore_permissions=True)
	change_log.log_change(
		"publish_portal", "Portal", doc.name,
		after={"version": doc.version, "status": doc.status, "release_notes": release_notes or ""},
	)
	return {"portal": doc.name, "status": doc.status, "version": doc.version}


@frappe.whitelist()
def admin_versions(portal):
	"""Version history for a portal (newest first)."""
	_require_access_manager()
	return frappe.get_all(
		"Portal Version",
		filters={"portal": portal},
		fields=["name", "version", "status", "published_by", "published_at", "release_notes"],
		order_by="version desc",
	)


@frappe.whitelist()
def admin_rollback(portal, version):
	"""Restore a portal's config from a published/superseded snapshot.

	Sets the portal back to Draft with the snapshot config so the change
	must be reviewed and re-published — rollback never auto-publishes.
	"""
	_require_access_manager()
	vname = frappe.db.get_value(
		"Portal Version",
		{"portal": portal, "version": cint(version)},
		"name",
	)
	if not vname:
		frappe.throw(_("Portal Version {0} v{1} not found.").format(portal, version), frappe.DoesNotExistError)
	snap = frappe.get_doc("Portal Version", vname)
	doc = frappe.get_doc("Portal", portal)
	doc.config = snap.config_snapshot
	doc.status = "Draft"
	doc.save()
	change_log.log_change(
		"rollback_portal", "Portal", doc.name,
		after={"restored_version": snap.version, "status": doc.status},
	)
	return {"portal": doc.name, "restored_version": snap.version, "status": doc.status}
