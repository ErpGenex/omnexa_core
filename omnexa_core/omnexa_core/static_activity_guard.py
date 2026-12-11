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
from frappe import _


# Only the Branch Activity screen (branch/company settings) may pick a
# static activity — everywhere else lists stay dynamic-only.
_LINK_SEARCH_STATIC_OK = frozenset({"Branch Activity"})


def _is_link_search() -> bool:
	"""True only while serving a Link-field lookup (``search_link``).

	``search_widget`` (the global Awesomebar) deliberately stays filtered —
	static activities must not surface as searchable records.
	"""
	cmd = (frappe.form_dict or {}).get("cmd") or ""
	return "search_link" in cmd


def _link_search_allows_static() -> bool:
	reference = (frappe.form_dict or {}).get("reference_doctype") or ""
	return reference in _LINK_SEARCH_STATIC_OK


def activity_list_pqc(user: str | None = None, doctype: str | None = None) -> str:
	"""PQC fragment for the ``Activity`` DocType: dynamic activities only.

	The single exception is a Link-field search issued from the
	``Branch Activity`` form (branch/company settings) — static activities
	must stay pickable there for sector/app tagging.
	"""
	if _is_link_search() and _link_search_allows_static():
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


# ---------------------------------------------------------------------------
# Server-side write guard — static activities are settings-only
# ---------------------------------------------------------------------------

# DocTypes whose *purpose* is activity administration — they may legitimately
# reference static (is_system=1) activities. Mirrors
# ACTIVITY_PICKER_SKIP_DOCTYPES in desk_navbar_form_scope.js.
ADMIN_ACTIVITY_DOCTYPES = frozenset({
	"Activity",
	"Branch Activity",
	"Activity Manifest",
	"Activity Template",
	"Activity Field Visibility",
	"Role Template Activity",
	"Workflow Template",
})

_FIELD_CACHE: dict[str, list[str]] = {}


def _activity_link_fields(doctype: str) -> list[str]:
	"""Fieldnames on ``doctype`` that Link to ``Activity`` (cached)."""
	if doctype in _FIELD_CACHE:
		return _FIELD_CACHE[doctype]
	fields = []
	try:
		for df in frappe.get_meta(doctype).fields:
			if df.fieldtype == "Link" and df.options == "Activity":
				fields.append(df.fieldname)
	except Exception:
		pass
	_FIELD_CACHE[doctype] = fields
	return fields


def _is_system_activity(name: str | None) -> bool:
	if not name:
		return False
	try:
		return bool(frappe.db.get_value("Activity", name, "is_system"))
	except Exception:
		return False


def _check_doc_activity_fields(doctype: str, name: str | None, getter) -> None:
	for fieldname in _activity_link_fields(doctype):
		value = getter(fieldname)
		if not value or not _is_system_activity(value):
			continue
		# Legacy records keep their stored value untouched — only block when the
		# field is being (re)assigned to a static activity.
		old = frappe.db.get_value(doctype, name, fieldname) if name else None
		if old == value:
			continue
		frappe.throw(
			_("Static/system activities can only be used in Company/Branch settings. "
			  "Please select a dynamic activity instead."),
			title=_("Invalid Activity"),
		)


def validate_activity_fields(doc, method: str | None = None) -> None:
	"""``doc_events['*']['validate']`` — reject static activities on operational
	documents (main doc + child-table rows). Whitelisted admin doctypes and
	install/migrate/patch flows are exempt."""
	if _provisioning_context() or doc is None:
		return
	if getattr(doc, "doctype", None) in ADMIN_ACTIVITY_DOCTYPES:
		return

	_check_doc_activity_fields(doc.doctype, getattr(doc, "name", None), doc.get)

	meta = frappe.get_meta(doc.doctype)
	for table_df in meta.get_table_fields():
		rows = doc.get(table_df.fieldname) or []
		for row in rows:
			_check_doc_activity_fields(
				row.doctype, getattr(row, "name", None), row.get
			)
