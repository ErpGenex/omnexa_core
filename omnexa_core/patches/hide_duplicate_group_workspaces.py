import frappe

# Group workspaces in module "Omnexa Core" that duplicate canonical
# module workspaces. They must not appear in workspace lists, sidebar
# items, module-wise workspace maps, or awesomebar results.
# Route aliases (desk_route_aliases.js) still redirect their URLs
# to the canonical workspaces.
DUPLICATE_WORKSPACES = (
	"Human Resources",
	"Education & Healthcare",
	"Specialized Services",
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
