# Copyright (c) 2026, Omnexa and contributors
# License: See license.txt

"""Idempotent IAM bootstrap — runs on after_install/after_migrate.

Creates custom fields, IAM roles, syncs the application registry and seeds
versioned defaults. Safe to run repeatedly: never overwrites customer data.
"""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from omnexa_core.omnexa_core.iam import engine

IAM_ROLES = [
	{"role_name": "IAM Administrator", "desk_access": 1},
	{"role_name": "Omnexa Super Admin", "desk_access": 1},
]

USER_CUSTOM_FIELDS = {
	"User": [
		{
			"fieldname": "iam_status",
			"label": "IAM Status",
			"fieldtype": "Select",
			"options": "Active\nSuspended\nDisabled",
			"default": "Active",
			"insert_after": "enabled",
			"read_only": 1,
		},
		{
			"fieldname": "iam_security_notes",
			"label": "IAM Security Notes",
			"fieldtype": "Small Text",
			"insert_after": "iam_status",
			"read_only": 1,
		},
	],
}


def ensure_iam_roles():
	for r in IAM_ROLES:
		if not frappe.db.exists("Role", r["role_name"]):
			frappe.get_doc({
				"doctype": "Role",
				"role_name": r["role_name"],
				"desk_access": r["desk_access"],
			}).insert(ignore_permissions=True)


def ensure_custom_fields():
	create_custom_fields(USER_CUSTOM_FIELDS, ignore_validate=True)


def bootstrap():
	ensure_iam_roles()
	ensure_custom_fields()
	try:
		engine.sync_application_registry()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "IAM app registry sync")
