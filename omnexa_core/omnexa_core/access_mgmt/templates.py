# Copyright (c) 2026, Omnexa and contributors
# License: See license.txt

"""Role Template catalog + seeding (UP-2).

Templates are data, not code: each entry maps to a `Role Template`
document. Roles/workspaces/permissions that do not exist on the site
are skipped at seed time so the catalog stays honest.
"""

import frappe
from frappe import _


def _perm(doctype, read=1, write=0, create=0, submit=0, cancel=0, delete=0, permlevel=0, **kw):
	row = {
		"target_doctype": doctype,
		"permlevel": permlevel,
		"read": read,
		"write": write,
		"create": create,
		"submit": submit,
		"cancel": cancel,
		"delete": delete,
		"if_owner": 0,
		"amend": 0,
	}
	row.update(kw)
	return row


SEED_TEMPLATES = [
	{
		"template_code": "finance-officer",
		"title": "Finance Officer",
		"title_ar": "مسؤول مالي",
		"color": "#2563eb",
		"icon": "accounting",
		"description": "Day-to-day accounting: journal entries, GL review, invoices.",
		"roles": ["Accounts User", "Accountant", "Finance"],
		"workspaces": ["Finance", "Accounting"],
		"activity_tags": ["financial_services", "trading"],
		"permissions": [
			_perm("Journal Entry", write=1, create=1, submit=1, cancel=1),
			_perm("Chart of Account"),
			_perm("Account Mapping Profile"),
			_perm("Account Mapping Template"),
			_perm("Sales Invoice", write=1, create=1, submit=1),
			_perm("Purchase Invoice", write=1, create=1, submit=1),
		],
	},
	{
		"template_code": "finance-executive",
		"title": "Finance Executive",
		"title_ar": "تنفيذي مالي",
		"color": "#7c3aed",
		"icon": "finance",
		"description": "Finance oversight: approvals, reports, treasury, financing.",
		"roles": ["Accounts Manager", "Finance Manager", "Finance Group Executive", "Finance Accounting Controller"],
		"workspaces": ["Finance", "Treasury", "Reports"],
		"activity_tags": ["financial_services"],
		"permissions": [
			_perm("Journal Entry", write=1, create=1, submit=1, cancel=1, delete=1),
			_perm("Chart of Account", write=1, create=1),
			_perm("Financing Agreement", write=1, create=1, submit=1),
			_perm("Financing Disbursement", write=1, create=1, submit=1),
			_perm("Financing Repayment", write=1, create=1, submit=1),
			_perm("Payment Entry", write=1, create=1, submit=1),
		],
	},
	{
		"template_code": "hr-officer",
		"title": "HR Officer",
		"title_ar": "مسؤول موارد بشرية",
		"color": "#059669",
		"icon": "hr",
		"description": "HR operations: employees, leave, attendance, payroll support.",
		"roles": ["HR User", "HR Manager"],
		"workspaces": ["HR", "Payroll"],
		"activity_tags": [],
		"permissions": [
			_perm("Employee", write=1, create=1),
			_perm("Leave Application", write=1, create=1, submit=1),
			_perm("Attendance", write=1, create=1),
		],
	},
	{
		"template_code": "construction-pm",
		"title": "Construction PM",
		"title_ar": "مدير مشروع إنشاءات",
		"color": "#d97706",
		"icon": "construction",
		"description": "Construction project management: projects, QS, documents, sites.",
		"roles": ["Projects User", "Projects Manager", "Project Manager", "Construction QS", "Construction Commercial Manager", "Construction Document Controller"],
		"workspaces": ["Projects", "Construction"],
		"activity_tags": ["construction", "engineering"],
		"permissions": [
			_perm("Project", write=1, create=1, submit=1),
			_perm("Task"),
			_perm("Stock Entry", write=1, create=1, submit=1),
		],
	},
	{
		"template_code": "auditor-grc",
		"title": "Auditor / GRC",
		"title_ar": "مدقق / حوكمة",
		"color": "#dc2626",
		"icon": "audit",
		"description": "Read-mostly audit & compliance access across financial and operational records.",
		"roles": ["Auditor", "Auditor (Insurance)"],
		"workspaces": ["Audit", "Reports"],
		"activity_tags": ["statutory_audit"],
		"permissions": [
			_perm("Journal Entry"),
			_perm("Chart of Account"),
			_perm("Sales Invoice"),
			_perm("Purchase Invoice"),
			_perm("Stock Ledger Entry"),
			_perm("Financing Agreement"),
		],
	},
	{
		"template_code": "inventory-officer",
	"title": "Inventory Officer",
		"title_ar": "مسؤول مخزون",
		"color": "#0891b2",
		"icon": "inventory",
		"description": "Warehouse and stock operations: receipts, issues, transfers, batches.",
		"roles": ["Warehouse Manager", "Purchase User"],
		"workspaces": ["Inventory", "Stock"],
		"activity_tags": ["trading", "manufacturing"],
		"permissions": [
			_perm("Stock Entry", write=1, create=1, submit=1, cancel=1),
			_perm("Stock Ledger Entry"),
			_perm("Warehouse", write=1, create=1),
			_perm("Batch", write=1, create=1),
			_perm("Item", write=1, create=1),
		],
	},
	{
		"template_code": "viewer",
		"title": "Viewer (Read-only)",
		"title_ar": "مشاهد (قراءة فقط)",
		"color": "#6b7280",
		"icon": "eye",
		"description": "Read-only access to core masters and reports.",
		"roles": ["All"],
		"workspaces": [],
		"activity_tags": [],
		"permissions": [
			_perm("Company"),
			_perm("Branch"),
			_perm("Activity"),
			_perm("Item"),
		],
	},
]


@frappe.whitelist()
def seed_role_templates():
	"""Idempotently create/update system Role Templates from the catalog."""
	created, updated, skipped = [], [], []
	existing_roles = set(frappe.get_all("Role", pluck="name"))
	existing_ws = set(frappe.get_all("Workspace", pluck="name"))
	existing_dt = set(frappe.get_all("DocType", pluck="name"))
	existing_act = set(frappe.get_all("Activity", pluck="name"))

	for tpl in SEED_TEMPLATES:
		code = tpl["template_code"]
		roles = [r for r in tpl["roles"] if r in existing_roles]
		workspaces = [w for w in tpl.get("workspaces", []) if w in existing_ws]
		activities = [a for a in tpl.get("activity_tags", []) if a in existing_act]
		permissions = [p for p in tpl.get("permissions", []) if p["target_doctype"] in existing_dt]

		if not roles:
			skipped.append(code)
			continue

		data = {
			"doctype": "Role Template",
			"template_code": code,
			"title": tpl["title"],
			"title_ar": tpl.get("title_ar"),
			"color": tpl.get("color", "#6b7280"),
			"icon": tpl.get("icon"),
			"description": tpl.get("description"),
			"is_system": 1,
			"roles": [{"role": r} for r in roles],
			"workspaces": [{"workspace": w, "default": 1} for w in workspaces],
			"activity_tags": [{"activity": a} for a in activities],
			"permissions": permissions,
		}

		if frappe.db.exists("Role Template", code):
			doc = frappe.get_doc("Role Template", code)
			doc.update({k: v for k, v in data.items() if k != "doctype"})
			doc.save(ignore_permissions=True)
			updated.append(code)
		else:
			doc = frappe.get_doc(data)
			doc.insert(ignore_permissions=True)
			created.append(code)

	frappe.db.commit()
	return {"created": created, "updated": updated, "skipped": skipped}
