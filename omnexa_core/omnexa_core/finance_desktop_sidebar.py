# Copyright (c) 2026, ErpGenEx
"""Filter desk sidebar — hide finance role-demo stubs; activity scope via app_visibility."""

from __future__ import annotations

import frappe

from .finance_demo.finance_role_demo import ROLE_DEMO_WORKSPACE_NAMES


def _drop_uninstalled_app_workspaces(pages: list) -> list:
	"""Drop workspaces owned by apps that are not installed on this site at all.

	Catches desks whose owning app is known via aliases / vertical registry even
	when their ``module`` points at Omnexa Core or another installed module.
	"""
	try:
		from omnexa_core.omnexa_core.app_visibility import _workspace_app_slug
	except Exception:
		return pages

	installed = set(frappe.get_installed_apps() or [])
	kept = []
	for page in pages:
		try:
			app = _workspace_app_slug(page)
		except Exception:
			app = None
		if app and app not in installed:
			continue
		kept.append(page)
	return kept


def _drop_uninstalled_module_workspaces(pages: list) -> list:
	"""Drop workspaces whose ``module`` belongs to an app not installed on this site.

	Ported from the former frappe.desk.desktop patch — keeps framework pristine
	while preserving identical sidebar filtering (module -> Module Def -> app_name).
	"""
	try:
		installed_apps = set(frappe.get_installed_apps(_ensure_on_bench=True) or [])
		app_modules = getattr(frappe.local, "app_modules", None) or {}
		installed_modules = {
			frappe.scrub(module)
			for app, modules in app_modules.items()
			if app in installed_apps
			for module in modules
		}
		module_app_names = {
			d.name: d.app_name
			for d in frappe.get_all("Module Def", fields=["name", "app_name"], ignore_permissions=True)
		}
	except Exception:
		return pages

	def _belongs(module) -> bool:
		if not module:
			return True
		if frappe.scrub(module) in installed_modules:
			return True
		if module in module_app_names:
			app_name = module_app_names[module]
			# custom modules have no app_name; they don't belong to any app
			return not app_name or app_name in installed_apps
		# module does not resolve to any Module Def -> cannot belong to an installed app
		return False

	return [p for p in pages if _belongs(p.get("module"))]


def _drop_empty_sector_groups(pages: list) -> list:
	"""Sector group headers only stay while at least one child workspace is visible."""
	try:
		from omnexa_core.omnexa_core.sector_registry import get_sector_parent_titles

		sector_titles = set(get_sector_parent_titles())
	except Exception:
		return pages
	if not sector_titles:
		return pages

	child_counts: dict[str, int] = {}
	for page in pages:
		parent = (page.get("parent_page") or "").strip()
		if parent:
			child_counts[parent] = child_counts.get(parent, 0) + 1

	kept = []
	for page in pages:
		title = (page.get("title") or page.get("name") or "").strip()
		name = (page.get("name") or "").strip()
		if (title in sector_titles or name in sector_titles) and not (
			child_counts.get(title, 0) or child_counts.get(name, 0)
		):
			continue
		kept.append(page)
	return kept


def filter_workspace_sidebar(result: dict) -> dict:
	"""Remove role-demo stub workspaces and out-of-activity desks from sidebar."""
	pages = result.get("pages") or []
	demo_keys = set(ROLE_DEMO_WORKSPACE_NAMES)
	try:
		from omnexa_core.omnexa_core.finance_demo.finance_role_demo import ROLE_SPECS

		for spec in ROLE_SPECS:
			for key in (spec.get("workspace"), spec.get("title")):
				if key:
					demo_keys.add(key)
	except Exception:
		pass
	filtered = [
		p
		for p in pages
		if (p.get("name") or "") not in demo_keys and (p.get("title") or "") not in demo_keys
	]
	# Hidden workspaces 404 on their route anyway — never list them, not even
	# for admins (has_access bypasses is_hidden upstream).
	filtered = [p for p in filtered if not p.get("is_hidden")]
	if len(filtered) != len(pages):
		result = {**result, "pages": filtered}

	try:
		from omnexa_core.omnexa_core.app_visibility import (
			_activity_filter_applies_to_user,
			_filter_workspace_pages,
			get_activity_hidden_apps,
			get_desk_hidden_for_user,
			get_user_company_activity,
		)

		if _activity_filter_applies_to_user():
			hidden = get_desk_hidden_for_user()
			if not hidden:
				hidden = get_activity_hidden_apps(get_user_company_activity())
			pages = result.get("pages") or []
			filtered = _filter_workspace_pages(pages, hidden)
			if len(filtered) != len(pages):
				result = {**result, "pages": filtered}
	except Exception:
		frappe.log_error(title="Omnexa: activity sidebar filter failed")

	# Never list workspaces of apps that are not installed, and never show an
	# empty sector group — a group stays only while it has at least one visible child.
	pages = result.get("pages") or []
	filtered = _drop_empty_sector_groups(
		_drop_uninstalled_app_workspaces(_drop_uninstalled_module_workspaces(pages))
	)
	if len(filtered) != len(pages):
		result = {**result, "pages": filtered}

	# Official centralized navigation order (omnexa_core registry).
	# Installed/permission filtering already happened upstream; this only
	# assigns the fixed system order — same on every device/site.
	try:
		from omnexa_core.omnexa_core.app_navigation_registry import order_sidebar_pages

		ordered = order_sidebar_pages(result.get("pages") or [])
		if ordered != (result.get("pages") or []):
			result = {**result, "pages": ordered}
	except Exception:
		frappe.log_error(title="Omnexa: navigation ordering failed")

	return result


def organize_by_business_categories(result: dict) -> dict:
	"""Deprecated — kept for backward compatibility; use sector_sidebar_sync instead."""
	return result


def get_raw_workspace_sidebar_items():
	from frappe.desk.desktop import get_workspace_sidebar_items as _orig

	return _orig()


@frappe.whitelist()
def get_workspace_sidebar_items():
	return filter_workspace_sidebar(get_raw_workspace_sidebar_items())
