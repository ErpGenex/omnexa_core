# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Ensure every business DocType carries the org-scope fields
``company`` / ``branch`` / ``activity``.

The desk navbar scope switcher and the ``before_validate`` hook
(``user_context.apply_company_branch_defaults``) already populate these
fields automatically — this module guarantees the *fields themselves*
exist on every business document so the linkage is universal.

Fields are added as Custom Fields (site data), so they apply to both
standard and custom DocTypes without touching app JSON files.
"""

from __future__ import annotations

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

from omnexa_core.omnexa_core.org_scope import _SCOPE_EXEMPT_DOCTYPES

# Modules that contain ERPGenex business documents. Anything outside
# these (Frappe framework modules, website/desk internals) is skipped.
_SCOPE_MODULE_PREFIXES = ("Omnexa", "ErpGenEx", "ERPGenex")
_SCOPE_MODULES = {
	"Student Management",
	"Attendance",
	"Educational Activities",
	"Parent Management",
	"Billing",
}

# Infrastructure / platform / pure-config DocTypes that are not
# business documents and must not grow scope fields.
_SCOPE_FIELD_EXEMPT_DOCTYPES = {
	# Dimension masters themselves
	"Branch", "Company", "Activity", "Activity Field Visibility",
	"Activity Manifest", "Branch Activity", "User Scope Assignment",
	# Platform / provisioning / integration internals
	"SaaS Customer Account", "SaaS Usage Snapshot", "SaaS Notification Log",
	"SaaS Audit Log", "SaaS Domain", "SaaS Payment", "SaaS Invoice",
	"SaaS Package", "SaaS Application", "Allocated Port",
	"Provisioning Stage Log", "Provisioning Request", "SaaS Subscription",
	"SaaS Tenant", "SaaS Plan", "SaaS Source Purchase",
	"SaaS Source Download Link", "SaaS License",
	"Activity Selection Wizard", "Mobile Device Token",
	"Education Laravel Sync Queue",
	# Omnexa Core config/log masters
	"Role Template", "Product Type", "Webhook Event Log",
	"Event Dead Letter", "Access Change Log",
	"Finance Borrower Document Type", "PM Project Template",
	# Intelligence / setup engines (system-generated internals)
	"Setup Intelligence Rule", "External Portal Link",
	"Omnexa User Assistant Guide", "Party Category",
	# Demo / N8N / AI employee plumbing
	"Demo Template", "Demo Provider", "Demo Generation Job", "Industry",
	"N8N Sync Log", "N8N Workflow", "N8N Event Subscription",
	"AI Conversation", "AI Vector Store", "AI Routing Rule", "AI Provider",
	"AI OCR Provider", "AI Conversation Message", "AI Channel Account",
	"AI Agent",
	# Maintenance / operational-risk / statutory-audit config masters
	"Core SLA Profile", "Core Classification Code",
	"Operational RCA Playbook", "Operational Risk Policy Version",
	"Operational External Ingestion Event", "Operational Risk Audit Snapshot",
	"Audit Risk Rule",
	# Fixed-asset config masters
	"Insurance Company", "Insurance Coverage Type",
	"Fixed Asset Status", "Fixed Asset Depreciation Method",
	# Legal org-structure masters (like Branch/Department)
	"Legal Office", "Legal Branch", "Legal Department", "Legal Jurisdiction",
	"Court", "Practice Area",
	# Gamification rule config
	"Energy Point Rule",
}

_SCOPE_FIELDS = (
	("company", "Company", "Company"),
	("branch", "Branch", "Branch"),
	("activity", "Activity", "Activity"),
)


def _is_scope_target(doctype: str, module: str | None) -> bool:
	if doctype in _SCOPE_EXEMPT_DOCTYPES or doctype in _SCOPE_FIELD_EXEMPT_DOCTYPES:
		return False
	if module and (module in _SCOPE_MODULES or module.startswith(_SCOPE_MODULE_PREFIXES)):
		return True
	return False


def _missing_scope_fields(doctype: str) -> list[dict]:
	"""Custom Field specs for scope fields the DocType does not have yet."""
	try:
		meta = frappe.get_meta(doctype)
	except Exception:
		return []
	out = []
	for fieldname, label, options in _SCOPE_FIELDS:
		if meta.has_field(fieldname):
			continue
		# Anchor: nest branch under company, activity under branch/company.
		insert_after = None
		if fieldname == "branch" and meta.has_field("company"):
			insert_after = "company"
		elif fieldname == "activity":
			if meta.has_field("branch"):
				insert_after = "branch"
			elif meta.has_field("company"):
				insert_after = "company"
		spec = {
			"fieldname": fieldname,
			"label": label,
			"fieldtype": "Link",
			"options": options,
			"in_list_view": 0,
			"in_standard_filter": 1 if fieldname == "activity" else 0,
			"reqd": 0,
			"hidden": 0,
		}
		if insert_after:
			spec["insert_after"] = insert_after
		out.append(spec)
	return out


def iter_scope_target_doctypes() -> list[str]:
	"""All business DocTypes that should carry org-scope fields."""
	dts = frappe.get_all(
		"DocType",
		filters={"istable": 0, "issingle": 0},
		fields=["name", "module"],
	)
	return [
		d.name
		for d in dts
		if _is_scope_target(d.name, d.module)
	]


def ensure_org_scope_fields() -> dict:
	"""Create missing company/branch/activity Custom Fields on business DocTypes.

	Idempotent — safe to run on every migrate. Returns a summary dict.
	"""
	if frappe.flags.in_install:
		return {"skipped": "in_install"}

	custom_fields_map: dict[str, list[dict]] = {}
	targets = 0
	for doctype in iter_scope_target_doctypes():
		missing = _missing_scope_fields(doctype)
		if not missing:
			continue
		targets += 1
		custom_fields_map[doctype] = missing

	created = 0
	if custom_fields_map:
		try:
			# ignore_validate: some legacy DocTypes carry latent invalid field
			# configs (e.g. Dynamic Link options) that fail full doctype
			# re-validation on any Custom Field insert. We only append Link
			# fields, so skipping the doctype-wide re-check is safe.
			create_custom_fields(custom_fields_map, update=True, ignore_validate=True)
			created = sum(len(v) for v in custom_fields_map.values())
			for dt in custom_fields_map:
				frappe.clear_cache(doctype=dt)
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Omnexa Core: ensure_org_scope_fields")
			raise

	return {
		"doctype_targets": targets,
		"fields_created_or_updated": created,
	}
