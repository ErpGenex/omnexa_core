# Copyright (c) 2026, Omnexa and contributors
# License: See license.txt

"""Access management whitelisted API (UP-2/UP-4/UP-7).

Every endpoint is gated: caller must be Administrator, hold System
Manager, or hold the `Access Manager` role. All mutations write an
`Access Change Log` row.
"""

import frappe
from frappe import _
from frappe.utils import cint

from omnexa_core.omnexa_core.access_mgmt import change_log
from omnexa_core.omnexa_core.access_mgmt.access_simulator import simulate_user_access, sod_warnings
from omnexa_core.omnexa_core.access_mgmt.permission_matrix import build_matrix, user_matrix, user_roles

ACCESS_MANAGER_ROLES = {"Administrator", "System Manager", "Access Manager"}


def _require_access_manager():
	roles = set(frappe.get_roles())
	if not (roles & ACCESS_MANAGER_ROLES):
		frappe.throw(_("Not permitted — Access Manager rights required."), frappe.PermissionError)


def _has_role(user, role):
	return bool(
		frappe.db.exists(
			"Has Role",
			{"parent": user, "parenttype": "User", "role": role},
		)
	)


def _set_user_role(user, role, enabled):
	if enabled and not _has_role(user, role):
		frappe.get_doc(
			{"doctype": "Has Role", "parent": user, "parenttype": "User", "parentfield": "roles", "role": role}
		).insert(ignore_permissions=True)
	elif not enabled and _has_role(user, role):
		name = frappe.db.get_value(
			"Has Role",
			{"parent": user, "parenttype": "User", "role": role},
			"name",
		)
		frappe.delete_doc("Has Role", name, ignore_permissions=True, force=True)


# ---------------------------------------------------------------- users


@frappe.whitelist()
def user_search(query="", limit=20):
	"""Search desk users for the access manager palette."""
	_require_access_manager()
	query = (query or "").strip()
	filters = {"enabled": 1}
	if query:
		filters["name"] = ["like", f"%{query}%"]
	return frappe.get_all(
		"User",
		filters=filters,
		fields=["name", "full_name", "user_image"],
		limit=cint(limit) or 20,
	)


@frappe.whitelist()
def list_users(limit=100):
	"""Users with their roles — for the user card wall."""
	_require_access_manager()
	users = frappe.get_all(
		"User",
		filters={"enabled": 1, "user_type": "System User"},
		fields=["name", "full_name", "user_image"],
		limit=cint(limit) or 100,
	)
	out = []
	for u in users:
		out.append(
			{
				"name": u.name,
				"full_name": u.full_name,
				"user_image": u.user_image,
				"roles": user_roles(u.name),
			}
		)
	return out


# ------------------------------------------------------- role templates


@frappe.whitelist()
def list_role_templates():
	"""All Role Templates for the drag palette (color/icon included)."""
	_require_access_manager()
	rows = frappe.get_all(
		"Role Template",
		fields=["name", "template_code", "title", "title_ar", "color", "icon", "is_system", "description"],
		order_by="title",
	)
	for r in rows:
		r["roles"] = frappe.get_all(
			"Role Template Role", filters={"parent": r.name}, pluck="role"
		)
	return rows


@frappe.whitelist()
def get_role_template(template_code):
	"""Full template detail incl. permissions matrix preview."""
	_require_access_manager()
	doc = frappe.get_doc("Role Template", template_code)
	return {
		"template_code": doc.template_code,
		"title": doc.title,
		"title_ar": doc.title_ar,
		"color": doc.color,
		"icon": doc.icon,
		"description": doc.description,
		"roles": [r.role for r in doc.roles],
		"workspaces": [w.workspace for w in doc.workspaces],
		"permissions": [
			{
				"doctype": p.target_doctype,
				"permlevel": p.permlevel,
				"read": p.read,
				"write": p.write,
				"create": p.create,
				"submit": p.submit,
				"cancel": p.cancel,
				"delete": p.delete,
				"if_owner": p.if_owner,
			}
			for p in doc.permissions
		],
	}


# ------------------------------------------------------------ mutations


@frappe.whitelist()
def apply_role_template(username, template_code, mode="add"):
	"""Apply a Role Template to a user.

	mode="add"     → grant the template's roles (default, non-destructive)
	mode="replace" → remove the user's other non-system roles first
	"""
	_require_access_manager()
	tpl = frappe.get_doc("Role Template", template_code)
	before = {"roles": user_roles(username)}

	if mode == "replace":
		for role in before["roles"]:
			if role not in {"All", "Guest"} and role not in {r.role for r in tpl.roles}:
				_set_user_role(username, role, False)

	added = []
	for row in tpl.roles:
		if not _has_role(username, row.role):
			_set_user_role(username, row.role, True)
			added.append(row.role)

	frappe.get_doc("User", username).save(ignore_permissions=True)  # refresh
	after = {"roles": user_roles(username), "added": added, "template": template_code}
	change_log.log_change("apply_role_template", "User", username, before, after)
	return after


@frappe.whitelist()
def set_user_roles(username, roles, mode="add"):
	"""Grant/revoke a list of roles on a user.

	roles: comma-separated or list. mode 'add' grants, 'remove' revokes,
	'set' replaces the user's role set entirely (keeps All/Guest).
	"""
	_require_access_manager()
	if isinstance(roles, str):
		roles = [r.strip() for r in roles.split(",") if r.strip()]
	roles = [r for r in roles if frappe.db.exists("Role", r)]
	before = {"roles": user_roles(username)}

	if mode == "set":
		keep = {"All", "Guest"} | set(roles)
		for role in before["roles"]:
			if role not in keep:
				_set_user_role(username, role, False)
		for role in roles:
			_set_user_role(username, role, True)
	elif mode == "remove":
		for role in roles:
			_set_user_role(username, role, False)
	else:
		for role in roles:
			_set_user_role(username, role, True)

	after = {"roles": user_roles(username)}
	change_log.log_change("set_user_roles", "User", username, before, after, note=f"mode={mode}")
	return after


# ------------------------------------------------------------- read APIs


@frappe.whitelist()
def get_user_access_matrix(username):
	"""Effective roles + permission rows for one user."""
	_require_access_manager()
	return {
		"user": username,
		"roles": user_roles(username),
		"matrix": user_matrix(username),
		"sod_warnings": sod_warnings(user_roles(username)),
	}


@frappe.whitelist()
def get_access_matrix(roles=None, doctype=None):
	"""Global doctype x role matrix for the access_matrix page."""
	_require_access_manager()
	role_list = [r.strip() for r in (roles or "").split(",") if r.strip()] or None
	return build_matrix(roles=role_list, doctype=doctype or None)


@frappe.whitelist()
def simulate(username, doctype=None):
	"""Preview what `username` can actually do — read-only."""
	_require_access_manager()
	result = simulate_user_access(username, doctype=doctype or None)
	result["sod_warnings"] = sod_warnings(result["roles"])
	return result


# --------------------------------------------------------- dashboards UP-5


@frappe.whitelist()
def dashboard_data(username=None):
	"""Resolved dashboard JSON for a user (own dashboard by default)."""
	user = username or frappe.session.user
	if username and user != frappe.session.user:
		_require_access_manager()
	from omnexa_core.omnexa_core.access_mgmt.dashboard_engine import dashboard_for_user

	return dashboard_for_user(user)


# ------------------------------------------------- dashboard grant UP-8


@frappe.whitelist(methods=["POST"])
def set_dashboard_access(username, enabled=0):
	"""Grant/revoke ``global_dashboard_access`` — the explicit flag required
	for ``/app/dashboard`` (General Manager dashboard). Access-Manager gated;
	never implied by role."""
	_require_access_manager()
	if not frappe.db.exists("User", username):
		frappe.throw(_("User {0} not found.").format(username), frappe.DoesNotExistError)
	frappe.db.set_value("User", username, "global_dashboard_access", 1 if cint(enabled) else 0)
	return {"user": username, "global_dashboard_access": cint(enabled)}


@frappe.whitelist()
def get_dashboard_access(username):
	"""Current ``global_dashboard_access`` flag for a user."""
	_require_access_manager()
	return {
		"user": username,
		"global_dashboard_access": cint(
			frappe.db.get_value("User", username, "global_dashboard_access") or 0
		),
	}
