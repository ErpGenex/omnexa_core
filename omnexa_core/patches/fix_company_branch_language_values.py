# Copyright (c) 2026, Omnexa and contributors
# License: MIT

"""Remap legacy Select values on company/branch language fields to Language codes.

``default_language`` / ``secondary_language`` on Company and Branch were
Select fields hardcoded to ``English`` / ``العربية`` before becoming Link
fields to the Language doctype (whose names are codes like ``en`` / ``ar``).
Sites that stored the old display values would otherwise show broken links.
"""

import frappe


LEGACY_VALUE_MAP = {
	"English": "en",
	"العربية": "ar",
}


def execute():
	for doctype in ("Company", "Branch"):
		for fieldname in ("default_language", "secondary_language"):
			for legacy, code in LEGACY_VALUE_MAP.items():
				frappe.db.sql(
					f"UPDATE `tab{doctype}` SET `{fieldname}` = %s WHERE `{fieldname}` = %s",
					(code, legacy),
				)
