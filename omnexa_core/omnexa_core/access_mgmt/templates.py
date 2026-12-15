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
		"category": "Accounting and Finance",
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
		"category": "Accounting and Finance",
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
		"category": "Human Resources",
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
		"category": "Projects and Construction",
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
		"category": "Read-only and External Access",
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
		"category": "Inventory",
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
		"category": "Read-only and External Access",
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
	{
		"template_code": "system-administrator",
		"title": "System Administrator",
		"title_ar": "مسؤول النظام",
		"category": "Executive Administration",
		"color": "#111827",
		"icon": "settings",
		"description": "Full system administration: users, roles, settings, integrations.",
		"roles": ["System Manager", "Workspace Manager", "Dashboard Manager"],
		"workspaces": [],
		"activity_tags": [],
		"permissions": [],
	},
	{
		"template_code": "executive-manager",
		"title": "Executive Manager",
		"title_ar": "مدير تنفيذي",
		"category": "Executive Administration",
		"color": "#1e3a8a",
		"icon": "executive",
		"description": "Cross-functional executive oversight with broad read access.",
		"roles": ["All"],
		"workspaces": ["Reports", "Dashboard Home"],
		"activity_tags": [],
		"permissions": [
			_perm("Journal Entry"), _perm("Sales Invoice"), _perm("Purchase Invoice"),
			_perm("Payment Entry"), _perm("Stock Ledger Entry"), _perm("Project"),
		],
	},
	{
		"template_code": "branch-manager",
		"title": "Branch Manager",
		"title_ar": "مدير فرع",
		"category": "Executive Administration",
		"color": "#3730a3",
		"icon": "branch",
		"description": "Branch-level operations oversight within assigned branch scope.",
		"roles": ["AC Branch Manager", "SR Branch Manager", "Sales Manager"],
		"workspaces": ["Finance", "Sales", "Reports"],
		"activity_tags": [],
		"permissions": [
			_perm("Journal Entry"), _perm("Sales Invoice", write=1, create=1),
			_perm("Payment Entry", write=1, create=1), _perm("Customer"),
		],
	},
	{
		"template_code": "chief-accountant",
		"title": "Chief Accountant",
		"title_ar": "رئيس الحسابات",
		"category": "Accounting and Finance",
		"color": "#0f766e",
		"icon": "accounting",
		"description": "Senior accounting: full ledger, tax, financial statements.",
		"roles": ["Accounts Manager", "Accounts User", "Cost Accountant", "Tax Officer"],
		"workspaces": ["Finance", "Accounting", "Reports"],
		"activity_tags": ["financial_services", "trading"],
		"permissions": [
			_perm("Journal Entry", write=1, create=1, submit=1, cancel=1, delete=1),
			_perm("Chart of Account", write=1, create=1),
			_perm("Sales Invoice", write=1, create=1, submit=1),
			_perm("Purchase Invoice", write=1, create=1, submit=1),
			_perm("Payment Entry", write=1, create=1, submit=1, cancel=1),
		],
	},
	{
		"template_code": "accountant",
		"title": "Accountant",
		"title_ar": "محاسب",
		"category": "Accounting and Finance",
		"color": "#115e59",
		"icon": "accounting",
		"description": "Day-to-day bookkeeping: entries, invoices, payments.",
		"roles": ["Accountant", "Accounts User"],
		"workspaces": ["Finance", "Accounting"],
		"activity_tags": [],
		"permissions": [
			_perm("Journal Entry", write=1, create=1, submit=1),
			_perm("Sales Invoice", write=1, create=1),
			_perm("Purchase Invoice", write=1, create=1),
			_perm("Payment Entry", write=1, create=1),
			_perm("Chart of Account"),
		],
	},
	{
		"template_code": "financial-controller",
		"title": "Financial Controller",
		"title_ar": "مراقب مالي",
		"category": "Accounting and Finance",
		"color": "#134e4a",
		"icon": "finance",
		"description": "Control & compliance: approvals, reconciliations, audit trail.",
		"roles": ["Finance Accounting Controller", "Cost Controller", "Auditor"],
		"workspaces": ["Finance", "Reports", "Audit"],
		"activity_tags": [],
		"permissions": [
			_perm("Journal Entry"), _perm("Account Mapping Profile"),
			_perm("Payment Entry"), _perm("Bank Account"),
			_perm("Sales Invoice"), _perm("Purchase Invoice"),
		],
	},
	{
		"template_code": "treasury-officer",
		"title": "Treasury Officer",
		"title_ar": "مسؤول الخزينة",
		"category": "Accounting and Finance",
		"color": "#0e7490",
		"icon": "treasury",
		"description": "Cash & treasury: payments, receipts, bank operations.",
		"roles": ["Finance Treasury Officer", "Accounts User"],
		"workspaces": ["Treasury", "Finance"],
		"activity_tags": [],
		"permissions": [
			_perm("Payment Entry", write=1, create=1, submit=1, cancel=1),
			_perm("Journal Entry", write=1, create=1),
			_perm("Bank Account"), _perm("Mode of Payment"),
		],
	},
	{
		"template_code": "sales-manager",
		"title": "Sales Manager",
		"title_ar": "مدير مبيعات",
		"category": "Sales and CRM",
		"color": "#1d4ed8",
		"icon": "sales",
		"description": "Sales team leadership: pipeline, targets, approvals.",
		"roles": ["Sales Manager", "Sales Master Manager"],
		"workspaces": ["Sales", "CRM", "Reports"],
		"activity_tags": ["trading"],
		"permissions": [
			_perm("Sales Invoice", write=1, create=1, submit=1, cancel=1),
			_perm("Customer", write=1, create=1), _perm("Payment Entry", write=1, create=1),
			_perm("CRM Opportunity"), _perm("CRM Lead"),
		],
	},
	{
		"template_code": "sales-representative",
		"title": "Sales Representative",
		"title_ar": "مندوب مبيعات",
		"category": "Sales and CRM",
		"color": "#2563eb",
		"icon": "sales",
		"description": "Field sales: orders, collections, customer visits.",
		"roles": ["Sales User", "Pharma Sales Representative"],
		"workspaces": ["Sales", "CRM"],
		"activity_tags": ["trading"],
		"permissions": [
			_perm("Sales Invoice", write=1, create=1),
			_perm("Customer"), _perm("Payment Entry", create=1),
			_perm("Delivery Note", create=1),
		],
	},
	{
		"template_code": "customer-service-agent",
		"title": "Customer Service Agent",
		"title_ar": "موظف خدمة عملاء",
		"category": "Sales and CRM",
		"color": "#0284c7",
		"icon": "support",
		"description": "Customer support: cases, interactions, follow-ups.",
		"roles": ["Support User", "Support Agent"],
		"workspaces": ["CRM", "Helpdesk"],
		"activity_tags": [],
		"permissions": [
			_perm("CRM Case Ticket"), _perm("CRM Interaction Log"),
			_perm("Customer"),
		],
	},
	{
		"template_code": "purchase-manager",
		"title": "Purchase Manager",
		"title_ar": "مدير مشتريات",
		"category": "Purchasing",
		"color": "#7c2d12",
		"icon": "purchase",
		"description": "Procurement leadership: suppliers, POs, approvals.",
		"roles": ["Purchase Manager", "Purchase Master Manager"],
		"workspaces": ["Purchase", "Buying", "Reports"],
		"activity_tags": [],
		"permissions": [
			_perm("Purchase Order", write=1, create=1, submit=1, cancel=1),
			_perm("Purchase Invoice", write=1, create=1, submit=1),
			_perm("Supplier", write=1, create=1),
		],
	},
	{
		"template_code": "purchase-officer",
		"title": "Purchase Officer",
		"title_ar": "مسؤول مشتريات",
		"category": "Purchasing",
		"color": "#9a3412",
		"icon": "purchase",
		"description": "Purchasing operations: orders, receipts, supplier docs.",
		"roles": ["Purchase User", "Buyer"],
		"workspaces": ["Purchase", "Buying"],
		"activity_tags": [],
		"permissions": [
			_perm("Purchase Order", write=1, create=1),
			_perm("Purchase Receipt", write=1, create=1, submit=1),
			_perm("Purchase Invoice", write=1, create=1),
			_perm("Supplier"),
		],
	},
	{
		"template_code": "warehouse-manager",
		"title": "Warehouse Manager",
		"title_ar": "مدير مستودع",
		"category": "Inventory",
		"color": "#166534",
		"icon": "warehouse",
		"description": "Warehouse leadership: stock, transfers, counts, valuation.",
		"roles": ["Warehouse Manager"],
		"workspaces": ["Inventory", "Stock"],
		"activity_tags": ["trading", "manufacturing"],
		"permissions": [
			_perm("Stock Entry", write=1, create=1, submit=1, cancel=1),
			_perm("Stock Ledger Entry"), _perm("Warehouse", write=1, create=1),
			_perm("Item", write=1, create=1), _perm("Batch", write=1, create=1),
		],
	},
	{
		"template_code": "project-manager",
		"title": "Project Manager",
		"title_ar": "مدير مشروع",
		"category": "Projects and Construction",
		"color": "#854d0e",
		"icon": "project",
		"description": "Project delivery: tasks, budgets, documents, sites.",
		"roles": ["Project Manager", "Projects Manager"],
		"workspaces": ["Projects", "Construction"],
		"activity_tags": ["construction", "engineering"],
		"permissions": [
			_perm("Project", write=1, create=1, submit=1),
			_perm("Task", write=1, create=1), _perm("Project Update"),
			_perm("Sales Invoice"), _perm("Purchase Invoice"),
		],
	},
	{
		"template_code": "site-supervisor",
		"title": "Site Supervisor",
		"title_ar": "مشرف موقع",
		"category": "Projects and Construction",
		"color": "#a16207",
		"icon": "site",
		"description": "Site operations: daily logs, tasks, materials, HSE.",
		"roles": ["Site Supervisor", "Site Engineer", "Construction HSE Officer"],
		"workspaces": ["Construction", "Projects"],
		"activity_tags": ["construction"],
		"permissions": [
			_perm("Task", write=1, create=1), _perm("Project"),
			_perm("Stock Entry", create=1),
		],
	},
	{
		"template_code": "hr-manager",
		"title": "HR Manager",
		"title_ar": "مدير موارد بشرية",
		"category": "Human Resources",
		"color": "#be185d",
		"icon": "hr",
		"description": "HR leadership: employees, payroll, policies, recruitment.",
		"roles": ["HR Manager", "HR User"],
		"workspaces": ["HR", "Payroll"],
		"activity_tags": [],
		"permissions": [
			_perm("Employee", write=1, create=1, delete=1),
			_perm("Leave Application", write=1, create=1, submit=1, cancel=1),
			_perm("Attendance", write=1, create=1), _perm("Payroll Entry"),
		],
	},
	{
		"template_code": "production-manager",
		"title": "Production Manager",
		"title_ar": "مدير إنتاج",
		"category": "Manufacturing",
		"color": "#4d7c0f",
		"icon": "manufacturing",
		"description": "Production leadership: work orders, capacity, quality.",
		"roles": ["Production Manager"],
		"workspaces": ["Manufacturing", "Workstation"],
		"activity_tags": ["manufacturing"],
		"permissions": [
			_perm("Work Order", write=1, create=1, submit=1),
			_perm("Stock Entry", write=1, create=1, submit=1),
			_perm("BOM"), _perm("Item"),
		],
	},
	{
		"template_code": "quality-controller",
		"title": "Quality Controller",
		"title_ar": "مراقب جودة",
		"category": "Manufacturing",
		"color": "#365314",
		"icon": "quality",
		"description": "Quality assurance: inspections, NCRs, certifications.",
		"roles": ["Quality Manager", "Construction QA Manager", "Pharma Quality Manager"],
		"workspaces": ["Quality", "Manufacturing"],
		"activity_tags": ["manufacturing"],
		"permissions": [
			_perm("Quality Inspection"), _perm("Stock Entry"),
			_perm("Item"), _perm("Batch"),
		],
	},
	{
		"template_code": "it-manager",
		"title": "IT Manager",
		"title_ar": "مدير تقنية معلومات",
		"category": "IT and Operations",
		"color": "#1f2937",
		"icon": "it",
		"description": "IT operations: system config, integrations, support.",
		"roles": ["System Manager", "Support Manager", "Website Manager"],
		"workspaces": ["Tools", "Settings", "Users"],
		"activity_tags": [],
		"permissions": [],
	},
	{
		"template_code": "technical-support",
		"title": "Technical Support",
		"title_ar": "دعم فني",
		"category": "IT and Operations",
		"color": "#374151",
		"icon": "support",
		"description": "Helpdesk & troubleshooting: tickets, issues, knowledge base.",
		"roles": ["Support User", "Support Agent"],
		"workspaces": ["Helpdesk", "Tools"],
		"activity_tags": [],
		"permissions": [
			_perm("Issue"), _perm("Customer"),
		],
	},
	{
		"template_code": "read-only-auditor",
		"title": "Read Only Auditor",
		"title_ar": "مدقق للقراءة فقط",
		"category": "Read-only and External Access",
		"color": "#6b7280",
		"icon": "eye",
		"description": "Strict read-only access for audits and reviews.",
		"roles": ["Auditor", "Prepared Report User"],
		"workspaces": ["Reports", "Audit"],
		"activity_tags": [],
		"permissions": [
			_perm("Journal Entry"), _perm("Sales Invoice"), _perm("Purchase Invoice"),
			_perm("Stock Ledger Entry"), _perm("Payment Entry"), _perm("Employee"),
		],
	},
	{
		"template_code": "external-consultant",
		"title": "External Consultant",
		"title_ar": "استشاري خارجي",
		"category": "Read-only and External Access",
		"color": "#9ca3af",
		"icon": "consultant",
		"description": "Limited external access: assigned projects and documents only.",
		"roles": ["Consultant", "External Engineering Consultant", "Portal Customer"],
		"workspaces": ["Projects"],
		"activity_tags": [],
		"permissions": [
			_perm("Project"), _perm("Task"),
		],
	},
]


@frappe.whitelist()
def seed_role_templates():
	"""Idempotently create/update system Role Templates from the catalog."""
	if not (frappe.flags.in_migrate or frappe.flags.in_install
			or frappe.has_permission("Role Template", "write")):
		frappe.throw(_("Not permitted"), frappe.PermissionError)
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
			"category": tpl.get("category"),
			"is_system": 1,
			"roles": [{"role": r} for r in roles],
			"workspaces": [{"workspace": w, "default": 1} for w in workspaces],
			"activity_tags": [{"activity": a} for a in activities],
			"permissions": permissions,
		}

		version = int(tpl.get("version") or 1)
		data["template_version"] = version

		if frappe.db.exists("Role Template", code):
			doc = frappe.get_doc("Role Template", code)
			stored_version = int(doc.template_version or 0)
			# Never silently overwrite customer-customized templates, and
			# only upgrade when the catalog ships a newer version.
			if doc.customized or stored_version >= version:
				skipped.append(code + (" (customized)" if doc.customized else ""))
				continue
			frappe.flags.iam_template_seed = True
			try:
				doc.update({k: v for k, v in data.items() if k != "doctype"})
				doc.save(ignore_permissions=True)
			finally:
				frappe.flags.iam_template_seed = False
			updated.append(code)
		else:
			frappe.flags.iam_template_seed = True
			try:
				doc = frappe.get_doc(data)
				doc.insert(ignore_permissions=True)
			finally:
				frappe.flags.iam_template_seed = False
			created.append(code)

	frappe.db.commit()
	return {"created": created, "updated": updated, "skipped": skipped}
