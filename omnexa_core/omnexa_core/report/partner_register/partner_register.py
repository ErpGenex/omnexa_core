# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

import frappe
from frappe import _


def execute(filters=None):
	filters = frappe._dict(filters or {})

	conditions = []
	params = {}
	if filters.company:
		conditions.append("cp.company = %(company)s")
		params["company"] = filters.company
	if filters.partner_type:
		conditions.append("cp.partner_type = %(partner_type)s")
		params["partner_type"] = filters.partner_type
	if filters.status:
		conditions.append("cp.status = %(status)s")
		params["status"] = filters.status
	if filters.expiring_only:
		conditions.append("cp.legal_doc_alert = 1")
	where = ("WHERE " + " AND ".join(conditions)) if conditions else ""

	data = frappe.db.sql(
		f"""
		SELECT
			cp.name,
			cp.company,
			cp.partner_name,
			cp.partner_type,
			cp.role,
			cp.nationality,
			cp.id_number,
			cp.id_expiry,
			cp.share_percent,
			cp.status,
			cp.legal_doc_alert,
			(SELECT COUNT(*) FROM `tabPartner Legal Document` d
				WHERE d.parent = cp.name AND d.parenttype = 'Company Partner') AS legal_doc_count,
			(SELECT COUNT(*) FROM `tabPartner Legal Document` d
				WHERE d.parent = cp.name AND d.parenttype = 'Company Partner'
				AND d.expiry_date IS NOT NULL AND d.expiry_date <= DATE_ADD(CURDATE(), INTERVAL 30 DAY)) AS expiring_doc_count
		FROM `tabCompany Partner` cp
		{where}
		ORDER BY cp.company, cp.partner_name
		""",
		params,
		as_dict=True,
	)

	columns = [
		{"label": _("Partner"), "fieldname": "name", "fieldtype": "Link", "options": "Company Partner", "width": 180},
		{"label": _("Company"), "fieldname": "company", "fieldtype": "Link", "options": "Company", "width": 120},
		{"label": _("Partner Name"), "fieldname": "partner_name", "fieldtype": "Data", "width": 180},
		{"label": _("Type"), "fieldname": "partner_type", "fieldtype": "Data", "width": 100},
		{"label": _("Role"), "fieldname": "role", "fieldtype": "Data", "width": 120},
		{"label": _("Nationality"), "fieldname": "nationality", "fieldtype": "Data", "width": 110},
		{"label": _("ID Number"), "fieldname": "id_number", "fieldtype": "Data", "width": 130},
		{"label": _("ID Expiry"), "fieldname": "id_expiry", "fieldtype": "Date", "width": 110},
		{"label": _("Share %"), "fieldname": "share_percent", "fieldtype": "Float", "width": 90},
		{"label": _("Status"), "fieldname": "status", "fieldtype": "Data", "width": 100},
		{"label": _("Legal Docs"), "fieldname": "legal_doc_count", "fieldtype": "Int", "width": 90},
		{"label": _("Expiring Docs"), "fieldname": "expiring_doc_count", "fieldtype": "Int", "width": 110},
		{"label": _("Doc Alert"), "fieldname": "legal_doc_alert", "fieldtype": "Check", "width": 90},
	]
	return columns, data
