# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Cleanup of records left pointing at DocTypes/Modules/Reports/Pages
that were removed by an app uninstall.

``frappe.installer.remove_app`` only deletes records whose ``module``
field points at the removed modules. References stored in DocType/Report/
Page targets (``dt``, ``doc_type``, ``document_type``, ``ref_doctype``,
``link_doctype``, workspace ``link_to``/``type`` targets, ...) survive and
later break desk pages with ``Could not find ...`` / ``DocType ... not
found`` link-validation errors.

``after_any_app_uninstall`` is wired to the ``after_app_uninstall`` hook so
every uninstall (bench or Marketplace) cleans up after itself.
"""

from __future__ import annotations

import frappe

# Top-level config documents that may own child rows — deleted via
# ``frappe.delete_doc`` so children cascade correctly.
_DELETE_DOC_TABLES = {
	"Report",
	"Dashboard Chart",
	"Number Card",
	"Module Onboarding",
	"Workflow",
	"Customize Form",
	"Client Script",
	"Server Script",
	"Print Format",
	"Notification",
	"Web Form",
	"Form Tour",
	"Page",
	"Workspace",
	"Web Template",
	"Website Theme",
	"User Permission",
	"ToDo",
	"Event",
	"Assignment Rule",
	"Auto Repeat",
	"Milestone Tracker",
	"Reminder",
	"Scheduler Event",
	"Kanban Board",
	"Calendar View",
	"List Filter",
	"Global Search DocType",
	"Desktop Icon",
	"Document Naming Rule",
	"User Document Type",
	"User Select Document Type",
	"Energy Point Rule",
	"Tag Link",
	"Amended Document Naming Settings",
	"Dashboard Chart Source",
	"Print Format Field Template",
	"Portal Menu Item",
}

# Standalone config tables with no child rows of their own — safe to purge
# with plain SQL deletes (much faster than delete_doc for hundreds of rows).
_SQL_PURGE_TABLES = {
	"Custom Field",
	"Property Setter",
	"Onboarding Step",
	"DocType Link",
	"Workflow Document State",
	"Workflow Transition",
	"Workflow Action Permitted Role",
}

# Pure history/log tables are intentionally never touched.
_HISTORY_TABLES = {
	"Comment",
	"Version",
	"Error Log",
	"Activity Log",
	"View Log",
	"Communication",
	"Communication Link",
	"Email Queue",
	"Email Unsubscribe",
	"Event Audit Log",
	"Event Dead Letter",
	"File",
	"DocShare",
	"Document Follow",
	"Document Share Key",
	"Dynamic Link",
	"Notification Log",
	"Notification Subscribed Document",
	"Integration Request",
	"Webhook",
	"Webhook Event Log",
	"Energy Point Log",
	"Submission Queue",
	"Session Default",
	"Logs To Clear",
	"Data Import",
	"Data Export",
	"Bulk Update",
	"Workflow Action",
	"Patch Log",
	"Scheduled Job Log",
	"RQ Job",
	"RQ Worker",
	"Recorder",
	"Recorder Query",
	"Recorder Suggested Index",
	"Translation",
	"DocType State",
	"Has Role",
	"DocPerm",
	"Custom DocPerm",
}


def _pluck(doctype: str, field: str = "name") -> set:
	try:
		return set(frappe.get_all(doctype, pluck=field, limit_page_length=0))
	except Exception:
		return set()


def _table_exists(doctype: str) -> bool:
	try:
		return bool(frappe.db.sql("SHOW TABLES LIKE %s", f"tab{doctype}"))
	except Exception:
		return False


_child_cache: dict[str, bool] = {}


def _is_child_table(doctype: str) -> bool:
	if doctype not in _child_cache:
		try:
			cols = {r[0] for r in frappe.db.sql(f"SHOW COLUMNS FROM `tab{doctype}`")}
			_child_cache[doctype] = "parent" in cols and "parenttype" in cols
		except Exception:
			_child_cache[doctype] = False
	return _child_cache[doctype]


def _delete_docs(doctype: str, names: list[str], stats: dict) -> None:
	for name in names:
		try:
			frappe.delete_doc(doctype, name, force=True, ignore_permissions=True)
			stats[doctype] = stats.get(doctype, 0) + 1
		except Exception as exc:  # noqa: BLE001 - cleanup must never break uninstall
			if doctype == "Report":
				try:
					frappe.db.delete("Report", name)
					stats[doctype] = stats.get(doctype, 0) + 1
					continue
				except Exception:
					pass
			frappe.log_error(f"orphan cleanup: delete {doctype} {name}: {exc}")


def _delete_names(doctype: str, names: list[str], stats: dict) -> None:
	if not names:
		return
	if doctype in _DELETE_DOC_TABLES and not _is_child_table(doctype):
		_delete_docs(doctype, names, stats)
	else:
		for i in range(0, len(names), 500):
			chunk = names[i : i + 500]
			placeholders = ",".join(["%s"] * len(chunk))
			frappe.db.sql(f"DELETE FROM `tab{doctype}` WHERE name IN ({placeholders})", tuple(chunk))
		stats[doctype] = stats.get(doctype, 0) + len(names)


def _cleanup_module_orphans(stats: dict) -> None:
	"""Delete records whose Link->Module Def field points at a removed module.

	Mirrors ``frappe.installer._delete_linked_documents`` but runs for every
	config doctype, catching leftovers from any earlier uninstall path.
	"""
	modules = _pluck("Module Def")
	if not modules:
		return

	fields = frappe.db.sql(
		"SELECT parent AS dt, fieldname FROM `tabDocField` "
		"WHERE fieldtype='Link' AND options='Module Def'",
		as_dict=True,
	)
	for f in fields:
		dt = f["dt"]
		if dt in ("DocType", "Module Onboarding", "Module Def", "DocField"):
			continue
		if dt in _HISTORY_TABLES or not _table_exists(dt):
			continue
		fieldname = f["fieldname"]
		try:
			rows = frappe.db.sql(
				f"SELECT name, `{fieldname}` v FROM `tab{dt}` "
				f"WHERE `{fieldname}` IS NOT NULL AND `{fieldname}` != ''",
				as_dict=True,
			)
		except Exception:
			continue
		bad = [r["name"] for r in rows if r.get("v") and r["v"] not in modules]
		_delete_names(dt, bad, stats)


def _cleanup_doctype_orphans(stats: dict) -> None:
	"""Delete config records whose Link->DocType field points at a removed DocType."""
	doctypes = _pluck("DocType")
	if not doctypes:
		return

	fields = frappe.db.sql(
		"SELECT parent AS dt, fieldname FROM `tabDocField` "
		"WHERE fieldtype='Link' AND options='DocType'",
		as_dict=True,
	)
	for f in fields:
		dt = f["dt"]
		if dt in _HISTORY_TABLES or dt in ("DocType", "Module Def", "DocField"):
			continue
		# Only touch known config tables or child tables; never arbitrary
		# transactional tables that merely happen to link to a DocType.
		if not _table_exists(dt):
			continue
		if (
			dt not in _DELETE_DOC_TABLES
			and dt not in _SQL_PURGE_TABLES
			and not _is_child_table(dt)
		):
			continue
		fieldname = f["fieldname"]
		try:
			rows = frappe.db.sql(
				f"SELECT name, `{fieldname}` v FROM `tab{dt}` "
				f"WHERE `{fieldname}` IS NOT NULL AND `{fieldname}` != ''",
				as_dict=True,
			)
		except Exception:
			continue
		bad = [r["name"] for r in rows if r.get("v") and r["v"] not in doctypes]
		_delete_names(dt, bad, stats)

	# Custom Field rows: `dt` is a Link->DocType field on the Custom Field doctype
	try:
		rows = frappe.db.sql(
			"SELECT name, dt v FROM `tabCustom Field` WHERE dt IS NOT NULL AND dt != ''",
			as_dict=True,
		)
		bad = [r["name"] for r in rows if r.get("v") and r["v"] not in doctypes]
		_delete_names("Custom Field", bad, stats)
	except Exception:
		pass


def _cleanup_workspace_links(stats: dict) -> None:
	"""Workspace link/shortcut targets are plain Data/Dynamic-Link fields,
	so generic Link->DocType cleanup cannot see them."""
	doctypes = _pluck("DocType")
	reports = _pluck("Report")
	pages = _pluck("Page")
	dashboards = _pluck("Dashboard")

	removed = 0
	# Workspace Link: link_type -> link_to target tables
	for link_type, valid in (("DocType", doctypes), ("Report", reports), ("Page", pages)):
		try:
			rows = frappe.db.sql(
				"SELECT name, link_to FROM `tabWorkspace Link` WHERE link_type=%s",
				(link_type,),
				as_dict=True,
			)
		except Exception:
			continue
		bad = [r["name"] for r in rows if r.get("link_to") and r["link_to"] not in valid]
		for i in range(0, len(bad), 500):
			chunk = bad[i : i + 500]
			placeholders = ",".join(["%s"] * len(chunk))
			frappe.db.sql(f"DELETE FROM `tabWorkspace Link` WHERE name IN ({placeholders})", tuple(chunk))
		removed += len(bad)

	# Workspace Shortcut: type -> link_to target tables
	for stype, valid in (
		("DocType", doctypes),
		("Report", reports),
		("Page", pages),
		("Dashboard", dashboards),
	):
		try:
			rows = frappe.db.sql(
				"SELECT name, link_to FROM `tabWorkspace Shortcut` WHERE type=%s",
				(stype,),
				as_dict=True,
			)
		except Exception:
			continue
		bad = [r["name"] for r in rows if r.get("link_to") and r["link_to"] not in valid]
		for i in range(0, len(bad), 500):
			chunk = bad[i : i + 500]
			placeholders = ",".join(["%s"] * len(chunk))
			frappe.db.sql(f"DELETE FROM `tabWorkspace Shortcut` WHERE name IN ({placeholders})", tuple(chunk))
		removed += len(bad)

	# URL shortcuts must keep the path in `url`, never in the Dynamic Link `link_to`
	try:
		frappe.db.sql(
			"UPDATE `tabWorkspace Shortcut` SET `url` = `link_to` "
			"WHERE `type`='URL' AND (`url` IS NULL OR `url`='') AND `link_to` IS NOT NULL AND `link_to` != ''"
		)
		frappe.db.sql(
			"UPDATE `tabWorkspace Shortcut` SET `link_to` = NULL WHERE `type`='URL' AND `link_to` IS NOT NULL"
		)
	except Exception:
		pass

	# Workspace Chart / Number Card / Custom Block name targets
	for table, col, target_table in (
		("tabWorkspace Chart", "chart_name", "tabDashboard Chart"),
		("tabWorkspace Number Card", "number_card_name", "tabNumber Card"),
		("tabWorkspace Custom Block", "custom_block_name", "tabCustom HTML Block"),
	):
		try:
			frappe.db.sql(
				f"DELETE w FROM `{table}` w LEFT JOIN `{target_table}` t ON t.name = w.`{col}` "
				f"WHERE w.`{col}` IS NOT NULL AND w.`{col}` != '' AND t.name IS NULL"
			)
			removed += frappe.db.sql("SELECT ROW_COUNT()")[0][0]
		except Exception:
			continue

	if removed:
		stats["Workspace links/shortcuts/blocks"] = stats.get("Workspace links/shortcuts/blocks", 0) + removed


def _cleanup_broken_doctypes(stats: dict) -> None:
	"""DocType records whose module was removed are unusable — delete them
	(and drop their tables) like a real uninstall would."""
	modules = _pluck("Module Def")
	if not modules:
		return
	try:
		rows = frappe.db.sql(
			"SELECT name, module FROM `tabDocType` WHERE module IS NOT NULL AND module != ''",
			as_dict=True,
		)
	except Exception:
		return
	for r in rows:
		if r.get("module") and r["module"] not in modules:
			name = r["name"]
			try:
				frappe.delete_doc("DocType", name, force=True, ignore_permissions=True)
				frappe.db.sql_ddl(f"DROP TABLE IF EXISTS `tab{name}`")
				stats["DocType"] = stats.get("DocType", 0) + 1
			except Exception as exc:  # noqa: BLE001
				frappe.log_error(f"orphan cleanup: drop DocType {name}: {exc}")


def _cleanup_broken_top_level(stats: dict) -> None:
	"""Module Onboarding / Workflow records pointing at removed modules or
	doctypes — delete via doc API so child rows cascade."""
	modules = _pluck("Module Def")
	doctypes = _pluck("DocType")

	if modules:
		try:
			rows = frappe.db.sql(
				"SELECT name, module v FROM `tabModule Onboarding` "
				"WHERE module IS NOT NULL AND module != ''",
				as_dict=True,
			)
			bad = [r["name"] for r in rows if r.get("v") and r["v"] not in modules]
			_delete_docs("Module Onboarding", bad, stats)
		except Exception:
			pass

	try:
		rows = frappe.db.sql(
			"SELECT name, document_type v FROM `tabWorkflow` "
			"WHERE document_type IS NOT NULL AND document_type != ''",
			as_dict=True,
		)
		bad = [r["name"] for r in rows if r.get("v") and r["v"] not in doctypes]
		_delete_docs("Workflow", bad, stats)
	except Exception:
		pass


def cleanup_orphaned_references() -> dict:
	"""Remove all config records pointing at deleted DocTypes/Modules.

	Returns a stats dict {doctype_or_group: deleted_count}. Safe to call
	repeatedly — it is a no-op when nothing is orphaned.
	"""
	stats: dict[str, int] = {}
	previous_ignore_links = getattr(frappe.flags, "ignore_links", False)
	frappe.flags.ignore_links = True
	_child_cache.clear()
	try:
		_cleanup_broken_top_level(stats)
		_cleanup_broken_doctypes(stats)
		_cleanup_module_orphans(stats)
		_cleanup_workspace_links(stats)
		_cleanup_doctype_orphans(stats)
		frappe.db.commit()
	finally:
		frappe.flags.ignore_links = previous_ignore_links
	return stats


def after_any_app_uninstall(app_name: str | None = None):
	"""``after_app_uninstall`` hook — purge references left by the removed app."""
	if not app_name:
		return
	try:
		cleanup_orphaned_references()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "orphan cleanup after uninstall failed")
