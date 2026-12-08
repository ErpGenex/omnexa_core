# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Flag app-bound Activity records as static/system (``is_system=1``).

Activities seeded from app manifests (``app_slug`` set) or referenced by an
``Activity Manifest`` express installed apps — they are static and must only
surface inside Company/Branch settings, never in dynamic pickers, report
filters, or registrations.

User-created dynamic activities (``is_system=0``, no ``app_slug``) are
untouched.
"""

import frappe


def execute():
	names = set()

	for row in frappe.get_all(
		"Activity",
		filters={"is_system": 0},
		fields=["name", "app_slug"],
	):
		if row.app_slug:
			names.add(row.name)

	if frappe.db.exists("DocType", "Activity Manifest"):
		for row in frappe.get_all(
			"Activity Manifest",
			filters={"activity": ["is", "set"]},
			fields=["activity"],
		):
			if row.activity:
				names.add(row.activity)

	fixed = 0
	for name in sorted(names):
		if frappe.db.get_value("Activity", name, "is_system"):
			continue
		frappe.db.set_value("Activity", name, "is_system", 1, update_modified=False)
		fixed += 1

	if fixed:
		frappe.db.commit()
	print(f"flag_app_bound_activities_as_system: flagged {fixed} activity record(s) as static/system")
