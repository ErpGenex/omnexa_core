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
from frappe.utils import cint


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
		fields=["name", "activity_code", "activity_name_en", "activity_name_ar", "sector", "status", "icon", "color", "description", "sort_order"],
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
	status: str = "Active",
	sort_order: int | str | None = None,
) -> dict:
	"""Create a user-defined (dynamic) activity. is_system=0, no app binding."""
	_require_write()
	if not activity_name_en or not activity_name_en.strip():
		frappe.throw(_("Activity name (EN) is required."), title=_("Validation"))
	if status not in ("Planned", "Active", "Suspended", "Retired"):
		frappe.throw(_("Invalid status {0}.").format(status), title=_("Validation"))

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
		"status": status,
		"icon": icon or "🧩",
		"color": color or "#6c757d",
		"sort_order": cint(sort_order) if sort_order is not None else 0,
	})
	doc.insert(ignore_permissions=True)
	return {"name": doc.name, "activity_code": doc.activity_code, "is_system": 0}


@frappe.whitelist(methods=["POST"])
def update_dynamic_activity(
	name: str,
	activity_name_en: str | None = None,
	activity_name_ar: str | None = None,
	sector: str | None = None,
	description: str | None = None,
	icon: str | None = None,
	color: str | None = None,
	status: str | None = None,
	sort_order: int | str | None = None,
) -> dict:
	"""Update a user-defined (dynamic) activity. System activities are read-only here."""
	_require_write()
	if not frappe.db.exists("Activity", name):
		frappe.throw(_("Activity {0} not found.").format(name))
	if frappe.db.get_value("Activity", name, "is_system"):
		frappe.throw(_("Static/system activities cannot be edited here."), title=_("Not Allowed"))

	doc = frappe.get_doc("Activity", name)
	if activity_name_en is not None:
		activity_name_en = activity_name_en.strip()
		if not activity_name_en:
			frappe.throw(_("Activity name (EN) is required."), title=_("Validation"))
		doc.activity_name_en = activity_name_en
	if activity_name_ar is not None:
		doc.activity_name_ar = activity_name_ar.strip() or doc.activity_name_en
	if sector is not None:
		doc.sector = sector.strip()
	if description is not None:
		doc.description = description
	if icon is not None:
		doc.icon = icon
	if color is not None:
		doc.color = color
	if status is not None:
		if status not in ("Planned", "Active", "Suspended", "Retired"):
			frappe.throw(_("Invalid status {0}.").format(status), title=_("Validation"))
		doc.status = status
	if sort_order is not None:
		doc.sort_order = cint(sort_order)
	doc.save(ignore_permissions=True)
	return {"name": doc.name}


@frappe.whitelist(methods=["POST"])
def delete_dynamic_activity(name: str) -> dict:
	"""Delete a dynamic activity — blocked while branch links or workflow
	templates still reference it (unassign/unbind first)."""
	_require_write()
	if not frappe.db.exists("Activity", name):
		frappe.throw(_("Activity {0} not found.").format(name))
	if frappe.db.get_value("Activity", name, "is_system"):
		frappe.throw(_("Static/system activities cannot be deleted here."), title=_("Not Allowed"))

	links = frappe.get_all("Branch Activity", filters={"activity": name}, pluck="name")
	if links:
		frappe.throw(
			_("Activity is assigned to {0} branch(es). Unassign them first.").format(len(links)),
			title=_("In Use"),
		)
	templates = frappe.get_all("Activity Template", filters={"activity": name}, pluck="name") \
		if frappe.db.exists("DocType", "Activity Template") else []
	if templates:
		frappe.throw(
			_("Activity has {0} workflow template link(s). Unbind them first.").format(len(templates)),
			title=_("In Use"),
		)
	doc = frappe.get_doc("Activity", name)
	doc.delete()
	return {"deleted": name}


@frappe.whitelist(methods=["POST"])
def unbind_activity_workflow(name: str) -> dict:
	"""Remove an Activity Template ↔ Workflow Template binding."""
	_require_write()
	if not frappe.db.exists("Activity Template", name):
		frappe.throw(_("Activity Template {0} not found.").format(name))
	doc = frappe.get_doc("Activity Template", name)
	doc.delete()
	return {"deleted": name}


@frappe.whitelist(methods=["POST"])
def assign_activity_to_branch(
	activity: str,
	branch: str | None = None,
	company: str | None = None,
	financial_mode: str = "branch_dependent",
	effective_from: str | None = None,
	notes: str | None = None,
) -> dict:
	"""Attach any Activity (static or dynamic) to a Branch via Branch Activity.
	Idempotent — returns existing link if present. When ``branch`` is omitted
	it falls back to the desk view-context branch."""
	_require_write()
	if not branch:
		from omnexa_core.omnexa_core.session_context import get_view_context

		branch = (get_view_context().get("branch") or "").strip() or None
	if not branch:
		frappe.throw(_("Branch is required."))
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


# ---------------------------------------------------------------------------
# Activity isolation provisioning — dedicated masters per (branch, activity)
# ---------------------------------------------------------------------------

def _wh_code_for(branch: str, activity: str) -> str:
	return f"{branch}-{activity}"[:60]


# Warehouse types every activity scope gets under its group warehouse.
_ACTIVITY_WH_TYPES = (
	("RM", "Raw Material"),
	("FG", "Finished Goods"),
	("GN", "General"),
)

# Standard GL account set provisioned under the activity's ACT- COA root.
# ``suffix`` → (account_class, purpose). INT-* powers inter-activity
# settlements / borrowing between activities of the same company.
_ACTIVITY_GL_SET = (
	("REV", "Revenue", "Revenue"),
	("COGS", "Expense", "Cost of Goods Sold"),
	("EXP", "Expense", "Operating Expense"),
	("INT-AR", "Asset", "Due from Other Activities"),
	("INT-AP", "Liability", "Due to Other Activities"),
	("BANK", "Asset", "Bank / Cash"),
)


def _cc_name_for(branch: str, activity: str) -> str:
	return f"{branch}-{activity}-CC"[:140]


def _activity_coa_root(company: str, activity: str) -> str:
	"""ACT-{code} Chart of Account root for the activity (any financial_mode)."""
	code = frappe.db.get_value("Activity", activity, "activity_code") or activity
	root_name = f"ACT-{code}"
	existing = frappe.db.get_value(
		"Chart of Account",
		{"company": company, "account_name": root_name},
		"name",
	)
	if existing:
		return existing
	parent = frappe.db.get_value(
		"Chart of Account",
		{"company": company, "parent_account": ["in", ("", None)]},
		"name",
		order_by="lft asc",
	) or frappe.db.get_value(
		"Chart of Account", {"company": company}, "name", order_by="lft asc"
	)
	act_en = frappe.db.get_value("Activity", activity, "activity_name_en") or activity
	doc = frappe.get_doc({
		"doctype": "Chart of Account",
		"company": company,
		"account_number": root_name,
		"account_name": root_name,
		"account_name_ar": frappe.db.get_value("Activity", activity, "activity_name_ar") or "",
		"parent_account": parent,
		"activity": activity,
		"account_class": "Expense",
		"description": f"Activity root for {act_en}",
	})
	doc.insert(ignore_permissions=True)
	return doc.name


def _ensure_activity_gl_accounts(company: str, activity: str, root_coa: str) -> list[str]:
	"""Create the standard GL leaf accounts under the activity COA root."""
	if frappe.db.get_value("Activity", activity, "is_system"):
		frappe.throw(_("Static/system activities have no CoA accounts."), title=_("Not Allowed"))
	act_en = frappe.db.get_value("Activity", activity, "activity_name_en") or activity
	code = frappe.db.get_value("Activity", activity, "activity_code") or activity
	created = []
	for suffix, acc_class, purpose in _ACTIVITY_GL_SET:
		account_number = f"{code}-{suffix}"
		if frappe.db.exists("Chart of Account", {"company": company, "account_number": account_number}):
			continue
		gl = frappe.get_doc({
			"doctype": "Chart of Account",
			"account_number": account_number,
			"account_name": f"{act_en} {purpose}",
			"account_name_ar": "",
			"company": company,
			"parent_account": root_coa,
			"activity": activity,
			"account_class": acc_class,
			"account_label": f"{act_en} {purpose}",
			"is_group": 0,
		})
		gl.flags.ignore_branch_access = True
		gl.insert(ignore_permissions=True)
		created.append(gl.name)
	return created


def isolation_coverage(activity: str, branch: str | None = None) -> dict:
	"""Count activity-tagged masters — shows how isolated the scope is."""
	filters = {"activity": activity}
	if branch:
		filters["branch"] = branch
	out = {}
	for dt in ("Customer", "Supplier", "Employee", "Warehouse", "Chart of Account", "Cost Center"):
		try:
			out[dt] = frappe.db.count(dt, filters)
		except Exception:
			out[dt] = None
	return out


@frappe.whitelist(methods=["POST"])
def provision_activity_scope(
	activity: str,
	branch: str,
	company: str | None = None,
	warehouse_type: str = "General",
	create_cost_center: int | str = 0,
) -> dict:
	"""Idempotently provision the isolated scope for one activity on a branch.

	Creates/ensures:
	* ``Branch Activity`` link (activity ↔ branch, Active)
	* a dedicated ``Warehouse`` tagged with the activity+branch
	* optionally a dedicated ``Cost Center`` tagged likewise

	Customers / suppliers / employees / GL accounts are tagged through their
	native ``activity`` field by users or seeds — this helper reports current
	coverage via ``isolation_coverage``.
	"""
	_require_write()
	if not frappe.db.exists("Activity", activity):
		frappe.throw(_("Activity {0} not found.").format(activity))
	if frappe.db.get_value("Activity", activity, "is_system"):
		frappe.throw(_("Static/system activities are managed from Company/Branch settings only."), title=_("Not Allowed"))
	if not frappe.db.exists("Branch", branch):
		frappe.throw(_("Branch {0} not found.").format(branch))
	branch_company = frappe.db.get_value("Branch", branch, "company")
	company = company or branch_company
	if branch_company and company and company != branch_company:
		frappe.throw(_("Branch {0} belongs to {1}, not {2}.").format(branch, branch_company, company))

	result = {"activity": activity, "branch": branch, "company": company, "created": {}}

	link = assign_activity_to_branch(activity, branch, company=company)
	result["branch_activity"] = link

	wh_code = _wh_code_for(branch, activity)
	group_name = f"{company}-{wh_code}"
	if frappe.db.exists("Warehouse", group_name):
		# Older provisions created a single leaf — promote it to a group.
		if not frappe.db.get_value("Warehouse", group_name, "is_group"):
			frappe.db.set_value("Warehouse", group_name, "is_group", 1)
		result["created"]["warehouse_group"] = {"name": group_name, "created": False}
	else:
		wh = frappe.get_doc({
			"doctype": "Warehouse",
			"warehouse_name": wh_code,
			"warehouse_code": wh_code,
			"company": company,
			"branch": branch,
			"activity": activity,
			"warehouse_type": warehouse_type if warehouse_type in (
				"Raw Material", "Finished Goods", "Transit", "Quarantine",
				"Consignment", "General", "Other",
			) else "General",
			"is_group": 1,
		})
		wh.flags.ignore_branch_access = True
		wh.insert(ignore_permissions=True)
		result["created"]["warehouse_group"] = {"name": wh.name, "created": True}

	# Each activity scope gets its own warehouse set under the group.
	children = []
	for suffix, wtype in _ACTIVITY_WH_TYPES:
		child_code = f"{wh_code}-{suffix}"[:60]
		child_name = f"{company}-{child_code}"
		if frappe.db.exists("Warehouse", child_name):
			children.append({"name": child_name, "created": False})
			continue
		child = frappe.get_doc({
			"doctype": "Warehouse",
			"warehouse_name": child_code,
			"warehouse_code": child_code,
			"company": company,
			"branch": branch,
			"activity": activity,
			"parent_warehouse": group_name,
			"warehouse_type": wtype,
			"is_group": 0,
		})
		child.flags.ignore_branch_access = True
		child.insert(ignore_permissions=True)
		children.append({"name": child.name, "created": True})
	result["created"]["warehouses"] = children

	if cint(create_cost_center):
		cc_name = _cc_name_for(branch, activity)
		cc_full = f"{company}-{cc_name}"
		if frappe.db.exists("Cost Center", cc_full):
			result["created"]["cost_center"] = {"name": cc_full, "created": False}
		else:
			cc = frappe.get_doc({
				"doctype": "Cost Center",
				"cost_center_name": cc_name,
				"company": company,
				"branch": branch,
				"activity": activity,
				"is_group": 0,
			})
			cc.flags.ignore_branch_access = True
			cc.insert(ignore_permissions=True)
			result["created"]["cost_center"] = {"name": cc.name, "created": True}

	# Chart of Accounts: ACT-{code} root + standard GL account set.
	if frappe.db.exists("DocType", "Chart of Account"):
		try:
			root_coa = _activity_coa_root(company, activity)
			result["created"]["coa_root"] = root_coa
			result["created"]["gl_accounts"] = _ensure_activity_gl_accounts(company, activity, root_coa)
		except Exception as exc:  # COA apps may differ per deployment
			frappe.log_error(f"activity scope COA provisioning failed: {exc}")
			result["created"]["coa_error"] = str(exc)[:200]

	result["coverage"] = isolation_coverage(activity, branch)
	return result
