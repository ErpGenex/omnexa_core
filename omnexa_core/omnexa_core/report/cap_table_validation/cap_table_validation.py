# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Cap-table validation (T2.9).

Validates ownership-share totals at two scopes:
  1. Company level  — sum of Active Company Partner.share_percent should be <= 100
     (== 100 expected when the register is complete; >100 is always an error).
  2. Activity level — sum of Activity Partner.share_percent_in_activity per
     Branch Activity should be <= 100.
"""

import frappe
from frappe import _


def execute(filters=None):
	filters = frappe._dict(filters or {})
	rows = []

	# --- Company-level cap table ---
	company_conds = "cp.status = 'Active'"
	params = {}
	if filters.company:
		company_conds += " AND cp.company = %(company)s"
		params["company"] = filters.company

	company_rows = frappe.db.sql(
		f"""
		SELECT cp.company,
			COUNT(*) AS partner_count,
			COALESCE(SUM(cp.share_percent), 0) AS total_share,
			GROUP_CONCAT(cp.partner_name ORDER BY cp.share_percent DESC SEPARATOR ', ') AS partners
		FROM `tabCompany Partner` cp
		WHERE {company_conds}
		GROUP BY cp.company
		""",
		params,
		as_dict=True,
	)
	for r in company_rows:
		total = float(r.total_share or 0)
		status = "ERROR" if total > 100 else ("OK" if abs(total - 100) < 0.01 else "INCOMPLETE")
		rows.append({
			"scope": "Company",
			"scope_name": r.company,
			"partner_count": r.partner_count,
			"total_share": total,
			"status": status,
			"partners": r.partners,
		})

	# --- Activity-level cap table (Branch Activity partners) ---
	ba_conds = "ba.status = 'Active'"
	if filters.company:
		ba_conds += " AND ba.company = %(company)s"

	activity_rows = frappe.db.sql(
		f"""
		SELECT ba.name AS branch_activity,
			ba.company,
			ba.branch,
			ba.activity,
			COUNT(ap.name) AS partner_rows,
			COALESCE(SUM(ap.share_percent_in_activity), 0) AS total_share
		FROM `tabBranch Activity` ba
		JOIN `tabActivity Partner` ap ON ap.parent = ba.name AND ap.parenttype = 'Branch Activity'
		WHERE {ba_conds}
		GROUP BY ba.name
		""",
		params,
		as_dict=True,
	)
	for r in activity_rows:
		total = float(r.total_share or 0)
		status = "ERROR" if total > 100 else ("OK" if abs(total - 100) < 0.01 else "INCOMPLETE")
		rows.append({
			"scope": "Activity",
			"scope_name": r.branch_activity,
			"partner_count": r.partner_rows,
			"total_share": total,
			"status": status,
			"partners": f"{r.branch} / {r.activity}",
		})

	columns = [
		{"label": _("Scope"), "fieldname": "scope", "fieldtype": "Data", "width": 90},
		{"label": _("Scope Name"), "fieldname": "scope_name", "fieldtype": "Data", "width": 220},
		{"label": _("Partners"), "fieldname": "partner_count", "fieldtype": "Int", "width": 90},
		{"label": _("Total Share %"), "fieldname": "total_share", "fieldtype": "Float", "width": 110},
		{"label": _("Status"), "fieldname": "status", "fieldtype": "Data", "width": 110},
		{"label": _("Detail"), "fieldname": "partners", "fieldtype": "Data", "width": 260},
	]
	return columns, rows
