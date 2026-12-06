# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Grant ``Finance Accounting Controller`` the same DocPerm rows as
``Accounts Manager``.

The finance demo roles were created for portal workspaces but never
received document permissions, leaving accounting users unable to create
invoices/entries. This clones every Accounts Manager permission row to
the controller role (skipping rows that already exist), so the role can
operate the full accounting document set.
"""

from __future__ import annotations

import frappe

SOURCE_ROLE = "Accounts Manager"
TARGET_ROLE = "Finance Accounting Controller"


def execute() -> None:
	if not frappe.db.exists("Role", TARGET_ROLE):
		return
	if not frappe.db.exists("Role", SOURCE_ROLE):
		return

	source_rows = frappe.get_all(
		"DocPerm",
		filters={"role": SOURCE_ROLE},
		fields=["name", "parent"],
	)
	parents = {r.parent for r in source_rows}
	existing = {
		(r.parent, r.permlevel)
		for r in frappe.get_all(
			"DocPerm",
			filters={"role": TARGET_ROLE, "parent": ["in", list(parents) or ["_"]]},
			fields=["parent", "permlevel"],
		)
	}
	added = 0
	for row in source_rows:
		doc = frappe.get_doc("DocPerm", row.name)
		if (doc.parent, doc.permlevel) in existing:
			continue
		new_doc = frappe.copy_doc(doc)
		new_doc.role = TARGET_ROLE
		new_doc.flags.ignore_permissions = True
		try:
			new_doc.insert(ignore_permissions=True)
			added += 1
			existing.add((doc.parent, doc.permlevel))
		except frappe.DuplicateEntryError:
			continue
	if added:
		frappe.clear_cache(doctype="DocPerm")
	frappe.db.commit()
	frappe.logger("omnexa_core").info(
		"grant_finance_controller_perms: added %s DocPerm rows", added)
