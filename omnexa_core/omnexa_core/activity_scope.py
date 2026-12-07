# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Static/system Activity (``is_system=1``) scoping.

Static activities are provisioned by apps and only surface inside
Branch/Company settings — they are never user-managed records.

* ``activity_list_pqc`` hides them from every list/report query on the
  ``Activity`` DocType — except Link-field searches, which must keep the
  full list so Company/Branch settings can still pick them.
* ``has_permission`` blocks write/delete on static activities for regular
  users (Administrator and install/migrate/patch flows stay exempt so
  app provisioning keeps working).
"""

from __future__ import annotations

import frappe


def _is_link_search() -> bool:
	"""True while serving a Link-field / search_widget lookup."""
	cmd = (frappe.form_dict or {}).get("cmd") or ""
	return "search_link" in cmd or "search_widget" in cmd


def activity_list_pqc(user: str | None = None) -> str:
	"""PQC fragment for the ``Activity`` DocType: dynamic activities only."""
	if _is_link_search():
		return ""
	return "`tabActivity`.`is_system` = 0"


def _provisioning_context() -> bool:
	return bool(
		getattr(frappe.flags, "in_install", False)
		or getattr(frappe.flags, "in_migrate", False)
		or getattr(frappe.flags, "in_patch", False)
	)


def has_permission(doc, user: str | None = None, ptype: str = "read") -> bool:
	"""Static activities are read-only for non-Administrator users."""
	if ptype not in ("create", "write", "delete", "submit", "cancel", "amend"):
		return True
	if not getattr(doc, "is_system", 0):
		return True
	if _provisioning_context():
		return True
	user = user or frappe.session.user
	return user == "Administrator"
