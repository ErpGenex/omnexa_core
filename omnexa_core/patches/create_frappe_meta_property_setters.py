# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Recreate DocType/DocField meta overrides that used to live as local
commits inside apps/frappe (now kept upstream-clean).

These are idempotent Property Setters — the supported Frappe mechanism —
so ``title_field`` / ``search_fields`` / ``in_list_view`` survive any
frappe upgrade and ``bench migrate``.
"""

from __future__ import annotations

import frappe
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

# (doc_type, field_name, property, value, property_type, for_doctype)
PROPERTY_SETTERS = [
	# Human-readable identity standard — link titles & search
	("Address", "", "title_field", "address_title", "Data", True),
	("Address", "", "search_fields", "address_title,address_line1,city", "Text", True),
	("Contact", "", "search_fields", "email_id,mobile_no,phone", "Text", True),
	("Email Unsubscribe", "", "search_fields", "email,reference_doctype", "Text", True),
	("Connected App", "", "search_fields", "provider_name,client_id,redirect_uri", "Text", True),
	# List-view visibility overrides previously baked into frappe DocType JSON
	("Data Import", "status", "in_list_view", "1", "Check", False),
	("User", "location", "in_list_view", "1", "Check", False),
]


def _exists(doc_type: str, field_name: str, prop: str) -> bool:
	return bool(
		frappe.db.exists(
			"Property Setter",
			{
				"doc_type": doc_type,
				"field_name": field_name,
				"property": prop,
			},
		)
	)


def execute() -> dict:
	created = []
	for doc_type, field_name, prop, value, prop_type, for_doctype in PROPERTY_SETTERS:
		if _exists(doc_type, field_name, prop):
			continue
		make_property_setter(
			doctype=doc_type,
			fieldname=field_name,
			property=prop,
			value=value,
			property_type=prop_type,
			for_doctype=for_doctype,
			validate_fields_for_doctype=False,
		)
		created.append(f"{doc_type}.{field_name or '(doctype)'}.{prop}")
	frappe.db.commit()
	return {"created": created}
