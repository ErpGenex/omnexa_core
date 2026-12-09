# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Grant finance officer roles read-only access to shared masters.

Each ``Finance * Officer`` / analyst role already has full permissions on
its own domain "Case" DocType, but cannot even *read* the shared masters
(Customer, GL Account, invoices...) that its forms link to — Link fields
and reports silently show nothing. This patch inserts read-only DocPerm
rows (``read=1`` only) on a fixed safe list, skipping rows that already
exist. It never grants write/create/submit.
"""

from __future__ import annotations

import frappe

OFFICER_ROLES = (
	"Finance Auto Officer",
	"Finance Consumer Officer",
	"Finance Credit Officer",
	"Finance Factoring Officer",
	"Finance GRC Officer",
	"Finance Leasing Officer",
	"Finance Manager (Insurance)",
	"Finance Microfinance Officer",
	"Finance Mortgage Officer",
	"Finance Risk Analyst",
	"Finance SME Officer",
	"Finance Treasury Officer",
)

READ_ONLY_DOCTYPES = (
	"Company",
	"Branch",
	"Activity",
	"Branch Activity",
	"Customer",
	"Supplier",
	"Chart of Account",
	"Account Type",
	"Cost Center",
	"Project",
	"Warehouse",
	"Item",
	"Mode of Payment",
	"Currency",
	"Fiscal Year",
	"Journal Entry",
	"Payment Entry",
	"Sales Invoice",
	"Purchase Invoice",
	"Delivery Note",
	"Sales Order",
	"Purchase Order",
	"Sales Quotation",
	"Purchase Quotation",
	"Purchase Receipt",
	"Stock Entry",
	"Bank Account",
	"Tax Rule",
)


def execute() -> None:
	doctypes = [dt for dt in READ_ONLY_DOCTYPES if frappe.db.exists("DocType", dt)]
	roles = [r for r in OFFICER_ROLES if frappe.db.exists("Role", r)]
	if not doctypes or not roles:
		return

	existing = {
		(r.parent, r.role)
		for r in frappe.get_all(
			"DocPerm",
			filters={"parent": ["in", doctypes], "role": ["in", roles]},
			fields=["parent", "role"],
		)
	}
	added = 0
	for role in roles:
		for dt in doctypes:
			if (dt, role) in existing:
				continue
			doc = frappe.new_doc("DocPerm")
			doc.parent = dt
			doc.parenttype = "DocType"
			doc.parentfield = "permissions"
			doc.role = role
			doc.read = 1
			doc.flags.ignore_permissions = True
			doc.insert(ignore_permissions=True)
			added += 1
	frappe.db.commit()
	print(f"grant_finance_officer_read_perms: added {added} read-only rows")
