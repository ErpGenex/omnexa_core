# Copyright (c) 2026, Omnexa and contributors
# License: See license.txt

"""Access simulator (UP-7) — "see what the user sees".

Read-only preview of a user's effective access WITHOUT logging in as
them. Uses `frappe.has_permission(..., user=...)` so role permissions,
Custom DocPerm and permission hooks are respected exactly as the real
check would. It never grants anything.
"""

import frappe
from frappe.utils import cint

from omnexa_core.omnexa_core.access_mgmt.permission_matrix import user_roles

PTYPES = ["read", "write", "create", "submit", "cancel", "amend", "delete", "report", "export", "print"]


def simulate_user_access(username, doctype=None, ptype="read"):
	"""Return effective access summary for `username`.

	Returns {
	  user, roles, doctypes: {dt: {ptype: bool, ...allowed ptypes}},
	  workspaces: [names the user can see],
	}
	"""
	if not frappe.db.exists("User", username):
		frappe.throw(frappe._("User {0} not found").format(username))

	roles = user_roles(username)
	doctype_names = frappe.get_all("DocType", filters={"istable": 0}, pluck="name")
	if doctype:
		doctype_names = [d for d in doctype_names if d == doctype]

	doctypes = {}
	for dt in sorted(doctype_names):
		allowed = {}
		for p in PTYPES:
			try:
				allowed[p] = bool(frappe.has_permission(dt, ptype=p, user=username))
			except Exception:
				allowed[p] = False
		if any(allowed.values()):
			doctypes[dt] = allowed

	return {
		"user": username,
		"roles": roles,
		"doctypes": doctypes,
		"doctypes_readable": sorted(d for d, v in doctypes.items() if v.get("read")),
		"workspaces": visible_workspaces(username, roles),
	}


def visible_workspaces(username, roles=None):
	"""Workspace names visible to the user (public, role-gated, or owned)."""
	if roles is None:
		roles = user_roles(username)
	role_set = set(roles)

	ws_rows = frappe.get_all(
		"Workspace",
		fields=["name", "public", "for_user", "is_hidden"],
		filters={"is_hidden": 0},
	)
	visible = []
	for ws in ws_rows:
		if ws.public or ws.for_user == username:
			visible.append(ws.name)
			continue
		ws_roles = set(
			frappe.get_all(
				"Has Role",
				filters={"parent": ws.name, "parenttype": "Workspace"},
				pluck="role",
			)
		)
		# Workspaces with no role rows and not public are hidden from non-owners
		if ws_roles and ws_roles & role_set:
			visible.append(ws.name)
	return sorted(visible)


def sod_warnings(roles):
	"""Segregation-of-duties hints — warn, never block (spec §4)."""
	warnings = []
	pairs = [
		({"Accounts User", "Accounts Manager"}, "maker/checker overlap on accounting roles"),
		({"Purchase User", "Purchase Manager"}, "purchasing maker/checker overlap"),
	]
	for required, msg in pairs:
		if required & set(roles):
			warnings.append(msg)
	return warnings
