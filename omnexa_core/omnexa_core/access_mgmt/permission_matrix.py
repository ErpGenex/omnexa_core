# Copyright (c) 2026, Omnexa and contributors
# License: See license.txt

"""Permission matrix builder (UP-3).

Builds the effective doctype x role permission picture from the real
Frappe tables — `tabDocPerm` + `tabCustom DocPerm` — so the UI never
reads DocPerm by hand. Custom DocPerm rows override standard DocPerm
for the same (doctype, role, permlevel).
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
	"""Yield {doctype, role, permlevel, perms} with Custom DocPerm applied."""
	std = frappe.get_all(
		"DocPerm",
		filters={"parenttype": "DocType"},
		fields=["parent", "role", "permlevel"] + PERM_FLAGS + ["if_owner"],
	)
	custom = frappe.get_all(
		"Custom DocPerm",
		fields=["parent", "role", "permlevel"] + PERM_FLAGS + ["if_owner"],
	)

	merged = {}
	for r in std:
		key = (r["parent"], r["role"], r.get("permlevel") or 0)
		merged[key] = _norm(r)
	# Custom DocPerm overrides per flag it sets (non-null values win).
	for r in custom:
		key = (r["parent"], r["role"], r.get("permlevel") or 0)
		base = merged.setdefault(key, {"permlevel": key[2], **{f: 0 for f in PERM_FLAGS}, "if_owner": 0})
		for f in PERM_FLAGS + ["if_owner"]:
			if r.get(f) is not None:
				base[f] = 1 if r.get(f) else 0

	for (dt, role, permlevel), perms in merged.items():
		if doctype_filter and dt not in doctype_filter:
			continue
		yield {"doctype": dt, "role": role, "permlevel": permlevel, "perms": perms}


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
