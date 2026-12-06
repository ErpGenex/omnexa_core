# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Add ``allow_document_posting`` Check field on User.

Lets a manager delegate document posting (submit) rights to a specific
user without granting a privileged role. Enforced server-side by
``omnexa_accounting.utils.posting_permissions.enforce_posting_permission``
on ``before_submit``. Idempotent — safe to re-run.
"""

from __future__ import annotations

import frappe


def execute() -> None:
	if frappe.db.exists(
		"Custom Field",
		{"dt": "User", "fieldname": "allow_document_posting"},
	):
		return
	frappe.get_doc(
		{
			"doctype": "Custom Field",
			"dt": "User",
			"fieldname": "allow_document_posting",
			"label": "Posting Permission (صلاحية الترحيل)",
			"fieldtype": "Check",
			"insert_after": "role_profile_name",
			"description": (
				"Allow this user to submit/post accounting and stock documents "
				"without holding a privileged finance role."
			),
		}
	).insert(ignore_permissions=True)
	frappe.db.commit()
