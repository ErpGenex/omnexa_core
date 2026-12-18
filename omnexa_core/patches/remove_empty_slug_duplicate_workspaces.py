import frappe
from frappe.utils import cint


def _slug(name: str) -> str:
	return (name or "").lower().replace(" ", "-")


def _workspace_stats(name: str) -> dict:
	return {
		"links": cint(frappe.db.sql("""
			SELECT COUNT(*) FROM `tabWorkspace Link` WHERE parent=%s
		""", name)[0][0]),
		"shortcuts": cint(frappe.db.sql("""
			SELECT COUNT(*) FROM `tabWorkspace Shortcut` WHERE parent=%s
		""", name)[0][0]),
		"public": cint(frappe.db.get_value("Workspace", name, "public") or 0),
		"is_hidden": cint(frappe.db.get_value("Workspace", name, "is_hidden") or 0),
		"content": frappe.db.get_value("Workspace", name, "content") or "",
	}


def _is_empty_loser(stats: dict) -> bool:
	content = (stats["content"] or "").strip()
	return (
		stats["links"] == 0
		and stats["shortcuts"] == 0
		and content in ("", "[]", "{}")
	)


def execute():
	"""Remove empty Workspace duplicates whose names slug to the same route.

	``validate_route_conflict`` rejects saving any Workspace whose slug matches
	another Page/Workspace/DocType name. Legacy sparse duplicates (e.g. the
	hidden ``engineering-consulting`` row next to canonical ``Engineering
	Consulting``) therefore fail on every save — breaking migrate-time
	workspace sync and the stale-link pruner. Empty losers are deleted;
	non-empty collisions are left untouched and logged.
	"""
	names = frappe.get_all("Workspace", pluck="name")
	groups: dict[str, list[str]] = {}
	for name in names:
		groups.setdefault(_slug(name), []).append(name)

	removed, skipped = [], []
	for slug, group in groups.items():
		if len(group) < 2:
			continue
		stats = {n: _workspace_stats(n) for n in group}
		# Canonical = public first, then most content, then fewest hidden flags.
		canonical = sorted(
			group,
			key=lambda n: (
				-stats[n]["public"],
				-(stats[n]["links"] + stats[n]["shortcuts"]),
				stats[n]["is_hidden"],
				n,
			),
		)[0]
		for name in group:
			if name == canonical:
				continue
			if _is_empty_loser(stats[name]):
				frappe.delete_doc("Workspace", name, force=True, ignore_permissions=True)
				removed.append(name)
			else:
				skipped.append(name)

	if removed:
		frappe.db.commit()
		frappe.clear_cache(doctype="Workspace")
	if skipped:
		frappe.log_error(
			"Omnexa Core: slug-colliding workspaces kept (non-empty)",
			"canonical kept; skipped non-empty duplicates: " + ", ".join(skipped),
		)
