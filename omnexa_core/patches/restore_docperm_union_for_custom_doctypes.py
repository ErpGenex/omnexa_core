# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Restore the standard DocPerm matrix on doctypes that have Custom DocPerm.

Frappe semantics (``Meta.set_custom_permissions``): when *any*
``Custom DocPerm`` row exists for a doctype, it **replaces** the entire
standard ``DocPerm`` matrix for that doctype — it is not merged per role.
Custom rows were added over time to grant extra roles (portal roles,
Tax Officer, Finance Group Executive, …) but each addition silently
revoked every standard role: ``Sales User``/``Accounts User``/
``System Manager`` lost access to ``Customer``, ``Sales Invoice``,
``Purchase Invoice``, ``Education Course`` and ~35 other doctypes.

This patch mirrors every standard ``DocPerm`` row into ``Custom DocPerm``
for doctypes that already have custom rows, producing the intended union:
standard roles keep their grants *and* the extra custom roles remain.

Idempotent — skips (parent, role, permlevel) tuples already present.
"""

from __future__ import annotations

import frappe

_FLAGS = [
	"read", "write", "create", "delete", "submit", "cancel", "amend",
	"report", "export", "import", "share", "print", "email", "select",
	"if_owner",
]


def execute() -> None:
	custom_rows = frappe.get_all(
		"Custom DocPerm",
		fields=["parent", "role", "permlevel"],
	)
	if not custom_rows:
		return

	custom_parents = {r.parent for r in custom_rows}
	existing = {(r.parent, r.role, r.permlevel or 0) for r in custom_rows}

	std_rows = frappe.get_all(
		"DocPerm",
		filters={"parenttype": "DocType", "parent": ["in", list(custom_parents)]},
		fields=["parent", "role", "permlevel"] + _FLAGS,
	)

	valid_fields = {df.fieldname for df in frappe.get_meta("Custom DocPerm").fields}
	inserted = 0
	for r in std_rows:
		key = (r.parent, r.role, r.permlevel or 0)
		if key in existing:
			continue
		values = {"doctype": "Custom DocPerm", "parent": r.parent, "role": r.role,
				  "permlevel": r.permlevel or 0}
		for f in _FLAGS:
			if f in valid_fields and r.get(f) is not None:
				values[f] = r.get(f)
		doc = frappe.get_doc(values)
		doc.flags.ignore_permissions = True
		doc.insert(ignore_permissions=True)
		existing.add(key)
		inserted += 1

	if inserted:
		frappe.db.commit()
	print(f"restore_docperm_union: added {inserted} Custom DocPerm rows")
