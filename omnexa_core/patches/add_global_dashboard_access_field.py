# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Add ``global_dashboard_access`` Check field on User.

Explicit per-user grant required to open ``/app/dashboard``. Never implied
by Administrator, System Manager, or any role — see
``omnexa_core.omnexa_core.dashboard_access_guard`` for enforcement.
Idempotent — safe to re-run.
"""

from __future__ import annotations

import frappe


def execute() -> None:
	if frappe.db.exists(
		"Custom Field",
		{"dt": "User", "fieldname": "global_dashboard_access"},
	):
		return
	frappe.get_doc(
		{
			"doctype": "Custom Field",
			"dt": "User",
			"fieldname": "global_dashboard_access",
			"label": "Global Dashboard Access (الوصول للوحة العامة)",
			"fieldtype": "Check",
			"insert_after": "allow_document_posting",
			"description": (
				"Explicit grant to open /app/dashboard. Not implied by any "
				"role — including Administrator and System Manager."
			),
		}
	).insert(ignore_permissions=True)
	frappe.db.commit()
