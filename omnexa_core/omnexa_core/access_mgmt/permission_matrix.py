# Copyright (c) 2026, Omnexa and contributors
# License: See license.txt

"""Permission matrix builder (UP-3).

Builds the effective doctype x role permission picture from the real
Frappe tables — `tabDocPerm` + `tabCustom DocPerm` — so the UI never
reads DocPerm by hand.

Frappe semantics (``Meta.set_custom_permissions``): if *any*
``Custom DocPerm`` row exists for a doctype, it **replaces** the whole
standard ``DocPerm`` matrix for that doctype — custom rows are NOT
merged per role. The effective matrix is therefore: custom rows when
present, otherwise standard rows.
"""

import frappe

PERM_FLAGS = ["read", "write", "create", "submit", "cancel", "amend", "delete", "report", "export", "import", "share", "print"]


def _norm(row):
	out = {"permlevel": row.get("permlevel") or 0}
	for f in PERM_FLAGS:
		out[f] = 1 if row.get(f) else 0
	out["if_owner"] = 1 if row.get("if_owner") else 0
	return out


def _perm_rows(doctype_filter=None):
	"""Yield {doctype, role, permlevel, perms} reflecting Frappe semantics:
	Custom DocPerm replaces the entire DocPerm matrix per doctype."""
	custom = frappe.get_all(
		"Custom DocPerm",
		fields=["parent", "role", "permlevel"] + PERM_FLAGS + ["if_owner"],
	)
	custom_parents = {r["parent"] for r in custom}

	rows = list(custom)
	std = frappe.get_all(
		"DocPerm",
		filters={"parenttype": "DocType", "parent": ["not in", list(custom_parents) or ["_"]]},
		fields=["parent", "role", "permlevel"] + PERM_FLAGS + ["if_owner"],
	)
	rows.extend(std)

	for r in rows:
		if doctype_filter and r["parent"] not in doctype_filter:
			continue
		yield {"doctype": r["parent"], "role": r["role"],
			   "permlevel": r.get("permlevel") or 0, "perms": _norm(r)}


def build_matrix(roles=None, doctype=None):
	"""Return rows for the access_matrix page.

	roles: optional list — restrict to these roles.
	doctype: optional single doctype name.
	"""
	dt_filter = {doctype} if doctype else None
	rows = [
		r
		for r in _perm_rows(dt_filter)
		if (not roles or r["role"] in roles)
	]
	rows.sort(key=lambda r: (r["doctype"], r["role"], r["permlevel"]))
	return rows


def user_roles(username):
	"""Effective roles of a user: explicit Has Role + implicit All/Guest."""
	roles = set(frappe.get_all("Has Role", filters={"parent": username, "parenttype": "User"}, pluck="role"))
	roles.add("All")
	if frappe.db.get_value("User", username, "user_type") == "Website User":
		roles.add("Guest")
	return sorted(roles)


def user_matrix(username):
	"""Matrix rows restricted to a single user's effective roles."""
	return build_matrix(roles=user_roles(username))
