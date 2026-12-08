"""
Patch: Add Activity filter to all reports that support Company/Branch context
This ensures tri-context (Company + Branch + Activity) is available for all reports
"""
import frappe

def execute():
	"""Add Activity filter to all reports that have Company/Branch filters"""
	reports = frappe.get_all(
		"Report",
		filters={"report_type": ["in", ["Script Report", "Query Report"]]},
		fields=["name", "filters"],
	)
	
	updated_count = 0
	for report in reports:
		try:
			filters = report.get("filters") or []
			if not isinstance(filters, list):
				continue
			
			# Check if Activity filter already exists
			has_activity = any(f.get("fieldname") == "activity" for f in filters)
			if has_activity:
				continue
			
			# Check if report has Company/Branch filters (indicates org context)
			has_company = any(f.get("fieldname") == "company" for f in filters)
			has_branch = any(f.get("fieldname") == "branch" for f in filters)
			
			if has_company or has_branch:
				# Add Activity filter
				filters.append({
					"fieldname": "activity",
					"fieldtype": "Link",
					"label": "Activity",
					"options": "Activity",
					"reqd": 0,
					"width": "180px"
				})
				
				frappe.db.set_value("Report", report.name, "filters", filters)
				updated_count += 1
				print(f"✓ Added Activity filter to: {report.name}")
		except Exception as e:
			print(f"✗ Error updating {report.name}: {e}")
	
	print(f"\nTotal reports updated: {updated_count}")
	return updated_count
