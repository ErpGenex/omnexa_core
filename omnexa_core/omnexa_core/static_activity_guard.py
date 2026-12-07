# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Static/system Activity (``is_system=1``) scoping.

Static activities are provisioned by apps and only surface inside
Branch/Company settings — they are never user-managed records.

* ``activity_list_pqc`` hides them from every list/report query on the
  ``Activity`` DocType — except Link-field searches, which must keep the
  full list so Company/Branch settings can still pick them.
* ``has_permission`` blocks create/write/delete on static activities for
  regular users (Administrator and install/migrate/patch flows stay
  exempt so app provisioning keeps working).
"""

from __future__ import annotations

import frappe


def _is_link_search() -> bool:
	"""True only while serving a Link-field lookup (``search_link``).

	``search_widget`` (the global Awesomebar) deliberately stays filtered —
	static activities must not surface as searchable records.
	"""
	cmd = (frappe.form_dict or {}).get("cmd") or ""
	return "search_link" in cmd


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


def has_permission(doc, ptype: str = "read", user: str | None = None, **_kwargs):
	"""Static activities have no user-facing screens at all.

	They are provisioned programmatically and referenced only inside
	Branch/Company settings — every permission (including read) is denied
	for non-Administrator users. Administrator and install/migrate/patch
	flows stay exempt so provisioning and emergency fixes keep working.
	"""
	if not getattr(doc, "is_system", 0):
		return None
	if _provisioning_context():
		return None
	user = user or frappe.session.user
	if user == "Administrator":
		return None
	return False
