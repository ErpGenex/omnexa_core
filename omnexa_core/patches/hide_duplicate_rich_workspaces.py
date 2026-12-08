import frappe

# Legacy sparse workspace duplicates shipped next to the richer
# app-generated workspaces. The rich variants are canonical
# (Maintenance Core, RE Development, RE Marketing, Engineering
# Consulting). Losers are hidden from every workspace list; route
# aliases redirect their URLs to the canonical slugs.
DUPLICATE_WORKSPACES = (
	"Maintenance",
	"Real Estate Development",
	"Real Estate Sales",
	"engineering-consulting",
	"Engineering Consulting (Hidden)",
	"Property Sales",
)


def execute():
	for name in DUPLICATE_WORKSPACES:
		if frappe.db.exists("Workspace", name):
			frappe.db.set_value(
				"Workspace",
				name,
				{"public": 0, "is_hidden": 1},
				update_modified=False,
			)

	frappe.clear_cache()
