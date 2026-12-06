# i18n:managed-catalog — bilingual/regional catalog; UI via ar.csv
# Copyright (c) 2026, ErpGenEx
"""Generic workcenter context — workspace links + portal pages."""

from __future__ import annotations

import frappe
from frappe import _

from omnexa_core.omnexa_core.app_logo_registry import get_logo_url
from omnexa_core.vertical_workcenter.portal_icon_resolver import resolve_portal_icon
from omnexa_core.vertical_workcenter.portal_role_policy import is_portal_admin
from omnexa_core.vertical_workcenter.registry import VERTICAL_WORKCENTER_REGISTRY, get_registry_entry

# Canonical desk routes: workcenter "back/home" links resolve to the app workspace.
WORKCENTER_ROUTE_OVERRIDES = {
	"omnexa_education": "/app/education",
	"omnexa_hr": "/app/hr",
}


def _app_installed(app: str) -> bool:
	return app in (frappe.get_installed_apps() or [])


def _workspace_page_portals(app: str) -> list[dict]:
	"""All Page links from vertical workspace catalog (dashboards + journey)."""
	from omnexa_core.omnexa_core.workspace_site_sync import _VERTICAL_WORKSPACE_MODULES

	mod_path = _VERTICAL_WORKSPACE_MODULES.get(app)
	if not mod_path:
		return []
	try:
		import importlib

		mod = importlib.import_module(mod_path)
		sections = getattr(mod, "WORKSPACE_SECTIONS", None) or []
		seen: set[str] = set()
		portals: list[dict] = []
		for _title, links in sections:
			for link_type, link_to, label in links:
				if link_type != "Page":
					continue
				if link_to in seen or link_to.endswith("-workcenter") or "demo-hub" in link_to:
					continue
				seen.add(link_to)
				portals.append(
					{
						"id": link_to,
						"label_en": label,
						"label_ar": label,
						"route": f"/app/{link_to
	}",
						"icon": resolve_portal_icon(app, "Page", link_to, label),
						"exists": bool(frappe.db.exists("Page", link_to))}
				)
		return portals
	except Exception:
		return []


def _journey_pages(app: str, slug: str) -> list[dict]:
	"""Pages matching {slug}-* with optional portal catalog in app."""
	pages = frappe.get_all(
		"Page",
		filters={"name": ["like", f"{slug}-%"]},
		fields=["name", "title"],
		limit=40,
		order_by="title asc",
	)
	out = []
	for p in pages:
		if p.name.endswith("-workcenter") or p.name.endswith("-demo-hub"):
			continue
		out.append(
			{
				"id": p.name,
				"label_en": p.title or p.name,
				"label_ar": p.title or p.name,
				"route": f"/app/{p.name
	}",
				"icon": resolve_portal_icon(app, "Page", p.name, p.title or p.name),
				"exists": True
	}
		)
	return out


def _workspace_journey_links(app: str) -> list[dict]:
	"""Try vertical workspace module for curated journey links."""
	from omnexa_core.omnexa_core.workspace_site_sync import _VERTICAL_WORKSPACE_MODULES

	mod_path = _VERTICAL_WORKSPACE_MODULES.get(app)
	if not mod_path:
		return []
	try:
		import importlib

		mod = importlib.import_module(mod_path)
		sections = getattr(mod, "WORKSPACE_SECTIONS", None) or []
		for title, links in sections:
			if "Journey" in title or "journey" in title.lower() or "Omnexa" in title:
				portals = []
				for link_type, link_to, label in links:
					if link_type != "Page":
						continue
					if "demo" in link_to.lower() and "hub" in link_to.lower():
						continue
					portals.append(
						{
							"id": link_to,
							"label_en": label,
							"label_ar": label,
							"route": f"/app/{link_to
	}",
							"icon": resolve_portal_icon(app, "Page", link_to, label),
							"exists": bool(frappe.db.exists("Page", link_to))}
					)
				return portals
	except Exception:
		return []
	return []


@frappe.whitelist()
def get_workcenter_context(app: str | None = None) -> dict:
	"""Generic workcenter payload for any registered vertical app."""
	app = (app or "").strip()
	entry = get_registry_entry(app)
	if not entry:
		frappe.throw(_("Unknown vertical app: {0}").format(app))
	if not _app_installed(app):
		frappe.throw(_("App {0} is not installed").format(app))

	slug = entry["slug"]
	wc_page = entry["workcenter"]
	from omnexa_core.vertical_workcenter.default_portal_catalog import get_grouped_portal_catalog_for_app

	groups = get_grouped_portal_catalog_for_app(app)
	if not groups:
		portals = _workspace_page_portals(app) or _journey_pages(app, slug)
		groups = [
			{
				"label_en": "Role Portals",
				"label_ar": "بوابات الأدوار",
				"portals": portals
	}
		]
	portals = []
	for g in groups:
		portals.extend(g.get("portals") or [])
	company = frappe.defaults.get_user_default("Company") or ""
	branch = frappe.defaults.get_user_default("Branch") or ""
	is_admin = frappe.session.user == "Administrator" or "System Manager" in frappe.get_roles()

	brand_en = entry["title_en"]
	brand_ar = entry["title_ar"]
	if app == "omnexa_healthcare":
		brand_en = "Omnexa Healthcare"
		brand_ar = "Omnexa Healthcare — الرعاية الصحية"
	if app == "erpgenex_legal":
		brand_en = "Al-Mansoori Law Firm"
		brand_ar = "مكتب المنصouri للمحاماة"

	from omnexa_core.vertical_workcenter.role_portal_context import build_workcenter_menu_sections

	menu_sections = build_workcenter_menu_sections(app, is_admin=is_admin)
	quick_links: list[dict] = []
	for section in menu_sections:
		quick_links.extend(section.get("items") or [])

	return {
		"app": app,
		"slug": slug,
		"workcenter_page": wc_page,
		"workcenter_route": WORKCENTER_ROUTE_OVERRIDES.get(app, f"/app/{wc_page}"),
		"title_en": entry["title_en"],
		"title_ar": entry["title_ar"],
		"brand_name_en": brand_en,
		"brand_name_ar": brand_ar,
		"portal_subtitle_en": "Outpatient portal" if app == "omnexa_healthcare" else "Role portal",
		"portal_subtitle_ar": "بوابة خارجية" if app == "omnexa_healthcare" else "بوابة دور",
		"use_clinic_portal_grid": app == "omnexa_healthcare",
		"logo_url": get_logo_url(app),
		"grouped_portals": groups,
		"portal_count": len(portals),
		"company": company,
		"branch": branch,
		"is_admin": is_admin,
		"can_simulate": is_admin,
		"is_portal_admin": is_portal_admin(),
		"status": entry.get("status"),
		"branch_demo_hint": _("Branch → Demo data → set activity → run simulation for this vertical"),
		"menu_sections": menu_sections,
		"quick_links": quick_links[:24],
		"dashboard": {
			"kpis": [
				{"title_en": "Role portals", "title_ar": "بوابات الأدوار", "value": len(portals), "icon": "🌐"},
				{"title_en": "Menu items", "title_ar": "عناصر القائمة", "value": len(quick_links), "icon": "📋"},
				{"title_en": "Workspace sections", "title_ar": "أقسام مساحة العمل", "value": len(menu_sections), "icon": "🏢"},
			],
			"quick_actions": quick_links[:8],
			"work_queue": [],
			"pending_tasks": [],
			"approvals": [],
			"charts": [
				{"title_en": "Activity Trend", "title_ar": "اتجاه النشاط", "type": "line"},
				{"title_en": "Operations", "title_ar": "العمليات", "type": "bar"},
			],
		},
		"kpis": [
			{"label_en": "Role portals", "label_ar": "بوابات الأدوار", "value": len(portals)},
			{"label_en": "Menu items", "label_ar": "عناصر القائمة", "value": len(quick_links)},
		],
	}


@frappe.whitelist()
def get_desk_context(app: str | None = None, role_key: str | None = None) -> dict:
	"""Unified desk-context endpoint for the Omnexa Desk Engine.

	Single entry point for every app dashboard/portal: returns the shared
	context schema consumed by omnexa-desk.js. ``role_key`` switches to the
	role-portal payload; otherwise the workcenter payload is returned.
	"""
	app = (app or "").strip()
	if not app:
		frappe.throw(_("app is required"))
	role_key = (role_key or "").strip()
	if role_key:
		from omnexa_core.vertical_workcenter.role_portal_context import get_role_portal_context

		return get_role_portal_context(app, role_key)
	return get_workcenter_context(app)


@frappe.whitelist()
def audit_all_workcenters() -> dict:
	from omnexa_core.vertical_workcenter.audit import audit_vertical_workcenters

	return audit_vertical_workcenters()
