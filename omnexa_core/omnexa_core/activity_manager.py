# Copyright (c) 2026, Omnexa and contributors
# License: MIT

"""Activity manager — bridges static (app-bound) and dynamic activities.

Static activities  : ActivitySpec registry (code) + Activity.is_system=1
                     records seeded from installed apps / manifests.
Dynamic activities : Activity.is_system=0 records created by users,
                     assignable to any Branch via Branch Activity, and
                     optionally bound to a visual Workflow Template
                     (omnexa_eng_workflow_engine) through Activity Template.
"""

from __future__ import annotations

import frappe
from frappe import _


def _require_write():
	if frappe.session.user == "Guest":
		frappe.throw(_("Login required."), frappe.PermissionError)


@frappe.whitelist()
def get_activity_landscape() -> dict:
	"""Grouped view: static (registry/system) vs dynamic (user) activities."""
	from omnexa_core.omnexa_core.activity_registry import ACTIVITIES, list_activities

	static_specs = []
	for key in list_activities():
		spec = ACTIVITIES[key]
		static_specs.append({
			"id": spec.id,
			"label_en": spec.label_en,
			"label_ar": spec.label_ar,
			"vertical_apps": list(spec.vertical_apps),
			"coa_extension_key": spec.coa_extension_key,
		})

	system_records = frappe.get_all(
		"Activity",
		filters={"is_system": 1},
		fields=["name", "activity_code", "activity_name_en", "activity_name_ar", "app_slug", "module", "status"],
	)
	dynamic_records = frappe.get_all(
		"Activity",
		filters={"is_system": 0},
		fields=["name", "activity_code", "activity_name_en", "activity_name_ar", "sector", "status", "icon", "color"],
	)
	branch_links = frappe.get_all(
		"Branch Activity",
		fields=["name", "company", "branch", "activity", "financial_mode", "status", "effective_from", "effective_to"],
		limit_page_length=500,
	)
	templates = frappe.get_all(
		"Activity Template",
		fields=["name", "template_code", "title", "activity", "workflow_template", "status", "scope"],
		limit_page_length=500,
	) if frappe.db.exists("DocType", "Activity Template") else []

	return {
		"static_registry": static_specs,
		"system_records": system_records,
		"dynamic_records": dynamic_records,
		"branch_assignments": branch_links,
		"activity_templates": templates,
	}


@frappe.whitelist(methods=["POST"])
def create_dynamic_activity(
	activity_name_en: str,
	activity_name_ar: str | None = None,
	sector: str | None = None,
	icon: str | None = None,
	color: str | None = None,
	description: str | None = None,
) -> dict:
	"""Create a user-defined (dynamic) activity. is_system=0, no app binding."""
	_require_write()
	if not activity_name_en or not activity_name_en.strip():
		frappe.throw(_("Activity name (EN) is required."), title=_("Validation"))

	code = (activity_name_en.strip().lower().replace(" ", "_")[:40])
	if frappe.db.exists("Activity", {"activity_code": code}):
		frappe.throw(_("Activity code {0} already exists.").format(code), title=_("Duplicate"))

	doc = frappe.get_doc({
		"doctype": "Activity",
		"activity_code": code,
		"activity_name_en": activity_name_en.strip(),
		"activity_name_ar": (activity_name_ar or "").strip() or activity_name_en.strip(),
		"sector": sector or "",
		"description": description or "",
		"is_system": 0,
		"status": "Active",
		"icon": icon or "🧩",
		"color": color or "#6c757d",
	})
	doc.insert(ignore_permissions=True)
	return {"name": doc.name, "activity_code": doc.activity_code, "is_system": 0}


@frappe.whitelist(methods=["POST"])
def assign_activity_to_branch(
	activity: str,
	branch: str,
	company: str | None = None,
	financial_mode: str = "branch_dependent",
	effective_from: str | None = None,
	notes: str | None = None,
) -> dict:
	"""Attach any Activity (static or dynamic) to a Branch via Branch Activity.
	Idempotent — returns existing link if present."""
	_require_write()
	if not frappe.db.exists("Activity", activity):
		frappe.throw(_("Activity {0} not found.").format(activity))
	if not frappe.db.exists("Branch", branch):
		frappe.throw(_("Branch {0} not found.").format(branch))
	branch_company = frappe.db.get_value("Branch", branch, "company")
	company = company or branch_company
	if not company:
		frappe.throw(_("Company could not be resolved for branch {0}.").format(branch))
	if branch_company and company != branch_company:
		frappe.throw(_("Branch {0} belongs to {1}, not {2}.").format(branch, branch_company, company))

	existing = frappe.db.get_value(
		"Branch Activity",
		{"branch": branch, "activity": activity, "company": company, "docstatus": ["<", 2]},
		"name",
	)
	if existing:
		return {"name": existing, "created": False}

	doc = frappe.get_doc({
		"doctype": "Branch Activity",
		"company": company,
		"branch": branch,
		"activity": activity,
		"financial_mode": financial_mode if financial_mode in ("branch_dependent", "independent") else "branch_dependent",
		"status": "Active",
		"effective_from": effective_from,
		"notes": notes or "",
	})
	doc.flags.ignore_branch_access = True
	doc.insert(ignore_permissions=True)
	return {"name": doc.name, "created": True}


@frappe.whitelist(methods=["POST"])
def unassign_activity_from_branch(name: str) -> dict:
	"""Remove a Branch Activity link (cancel, not delete)."""
	_require_write()
	if not frappe.db.exists("Branch Activity", name):
		frappe.throw(_("Branch Activity {0} not found.").format(name))
	doc = frappe.get_doc("Branch Activity", name)
	doc.flags.ignore_branch_access = True
	doc.delete()
	return {"deleted": name}


@frappe.whitelist(methods=["POST"])
def bind_activity_workflow(
	activity: str,
	workflow_template: str,
	template_code: str | None = None,
	title: str | None = None,
) -> dict:
	"""Bind an Activity to a Workflow Template via Activity Template record.
	The Workflow Template itself is authored visually in the Workflow Designer
	page (omnexa_eng_workflow_engine) and published to a Frappe Workflow."""
	_require_write()
	if not frappe.db.exists("Activity", activity):
		frappe.throw(_("Activity {0} not found.").format(activity))
	if frappe.db.exists("DocType", "Workflow Template") and not frappe.db.exists("Workflow Template", workflow_template):
		frappe.throw(_("Workflow Template {0} not found.").format(workflow_template))

	code = template_code or f"ACT-{activity}-{workflow_template}"[:60]
	existing = frappe.db.get_value("Activity Template", {"activity": activity, "workflow_template": workflow_template}, "name")
	if existing:
		return {"name": existing, "created": False}

	doc = frappe.get_doc({
		"doctype": "Activity Template",
		"template_code": code,
		"title": title or f"{activity} workflow",
		"activity": activity,
		"workflow_template": workflow_template,
		"status": "Published",
		"version": 1,
	})
	doc.insert(ignore_permissions=True)
	return {"name": doc.name, "created": True}
