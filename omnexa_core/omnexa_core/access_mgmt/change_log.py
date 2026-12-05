# Copyright (c) 2026, Omnexa and contributors
# License: See license.txt

"""Access Change Log — append-only audit ledger for permission changes (UP-7).

Every role/template/dashboard mutation made through `access_mgmt.api`
records one row here: who, when, target, action, before/after JSON.
"""

import json

import frappe
from frappe.utils import now_datetime


def log_change(action, target_type, target, before=None, after=None, note=None):
	"""Append an audit row. Never raises — logging must not break the operation."""
	try:
		doc = frappe.get_doc(
			{
				"doctype": "Access Change Log",
				"user": frappe.session.user,
				"action": action,
				"target_type": target_type,
				"target": target,
				"before_json": json.dumps(before, ensure_ascii=False, default=str) if before is not None else None,
				"after_json": json.dumps(after, ensure_ascii=False, default=str) if after is not None else None,
				"note": note,
				"timestamp": now_datetime(),
			}
		)
		doc.insert(ignore_permissions=True)
		frappe.db.commit()
	except Exception:
		frappe.log_error(title="Access Change Log write failed")
