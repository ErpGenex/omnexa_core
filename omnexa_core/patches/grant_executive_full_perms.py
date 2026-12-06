# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Grant ``Finance Group Executive`` (the manager role) every permission
on every DocType — "all permissions without exception".

Two permission layers exist in this system:

* ``DocPerm`` — the standard role matrix (covers ~all doctypes).
* ``Custom DocPerm`` — when ANY row exists for a doctype it *replaces*
  the whole standard matrix for that doctype (39 doctypes are affected,
  including Sales Invoice / Purchase Invoice / Customer). Those doctypes
  therefore need explicit ``Custom DocPerm`` rows for the executive —
  and for ``Finance Accounting Controller`` so the accountant clone of
  Accounts Manager is not silently locked out either.
"""

from __future__ import annotations

import frappe

EXECUTIVE_ROLE = "Finance Group Executive"
ACCOUNTING_ROLE = "Finance Accounting Controller"

_RIGHTS = {
	"read": 1, "write": 1, "create": 1, "delete": 1, "submit": 1,
	"cancel": 1, "amend": 1, "report": 1, "export": 1, "import": 1,
	"share": 1, "print": 1, "email": 1, "select": 1,
	"if_owner": 0, "permlevel": 0,
}


def _target_doctypes() -> list[str]:
	return frappe.get_all(
		"DocType",
		filters={"istable": 0, "is_virtual": 0},
		pluck="name",
	)


def _ensure_docperm(doctype: str, role: str) -> str:
	"""Return 'created'|'updated'|'exists'."""
	existing = frappe.db.get_value(
		"DocPerm",
		{"parent": doctype, "role": role, "permlevel": 0},
		"name",
	)
	if existing:
		frappe.db.set_value("DocPerm", existing, _RIGHTS, update_modified=False)
		return "updated"
	doc = frappe.get_doc({
		"doctype": "DocPerm",
		"parent": doctype,
		"parentfield": "permissions",
		"parenttype": "DocType",
		"idx": 99,
		"role": role,
		**_RIGHTS,
	})
	doc.flags.ignore_permissions = True
	doc.insert(ignore_permissions=True)
	return "created"


def _ensure_custom_docperm(doctype: str, role: str) -> str:
	existing = frappe.db.get_value(
		"Custom DocPerm",
		{"parent": doctype, "role": role, "permlevel": 0},
		"name",
	)
	if existing:
		frappe.db.set_value("Custom DocPerm", existing, _RIGHTS,
							update_modified=False)
		return "updated"
	doc = frappe.get_doc({
		"doctype": "Custom DocPerm",
		"parent": doctype,
		"role": role,
		**_RIGHTS,
	})
	doc.flags.ignore_permissions = True
	doc.insert(ignore_permissions=True)
	return "created"


def execute() -> None:
	if not frappe.db.exists("Role", EXECUTIVE_ROLE):
		return

	doctypes = _target_doctypes()
	custom_parents = {
		r.parent for r in frappe.get_all("Custom DocPerm", fields=["parent"])
	}

	stats = {"docperm_created": 0, "docperm_updated": 0,
			 "custom_created": 0, "custom_updated": 0}
	for dt in doctypes:
		result = _ensure_docperm(dt, EXECUTIVE_ROLE)
		stats["docperm_" + result] += 1
		if dt in custom_parents:
			for role in (EXECUTIVE_ROLE, ACCOUNTING_ROLE):
				if not frappe.db.exists("Role", role):
					continue
				result = _ensure_custom_docperm(dt, role)
				stats["custom_" + result] += 1

	# DocType meta (incl. its permissions child table) is cached per-doctype —
	# a full cache clear is required or stale permission sets keep applying.
	frappe.clear_cache()
	frappe.db.commit()
	frappe.logger("omnexa_core").info(
		"grant_executive_full_perms: %s", stats)
