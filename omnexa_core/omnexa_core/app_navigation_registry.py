# Copyright (c) 2026, ErpGenEx
"""Centralized Application Navigation Registry.

Single source of truth for the official ERPGenex application order.
Version-controlled inside the omnexa_core package so the same order ships
with every installation — no LocalStorage / Cookies / browser state involved.

Display rule: a sidebar page or launcher app is shown only when it is
installed on the site, enabled, registered (or unregistered-new -> tail),
and permitted for the current user. Permission/installed filtering happens
upstream (frappe desk + app_visibility); this module only owns ORDER.
"""

from __future__ import annotations

import re

import frappe

# Official Default System Navigation Order (46 entries).
# workspace_names: sidebar Workspace names/titles that represent this app
#   (emoji/alias duplicates intentionally included so they inherit the slot).
# app_slug: owning Frappe app — used for /apps launcher ordering and for
#   ordering workspaces whose module resolves to the app but whose name is
#   not listed (e.g. "X Governance" desks).
APP_NAVIGATION_REGISTRY: list[dict] = [
	{"application_id": "dashboard", "application_name": "Dashboard", "sort_order": 1, "is_core": True,
	 "app_slug": "frappe", "workspace_names": ["Dashboard Home"]},
	{"application_id": "accounting", "application_name": "Accounting", "sort_order": 2, "is_core": True,
	 "app_slug": "omnexa_accounting", "workspace_names": ["Accounting"]},
	{"application_id": "sell", "application_name": "Sell", "sort_order": 3, "is_core": True,
	 "app_slug": "omnexa_core", "workspace_names": ["Sell"]},
	{"application_id": "buy", "application_name": "Buy", "sort_order": 4, "is_core": True,
	 "app_slug": "omnexa_core", "workspace_names": ["Buy"]},
	{"application_id": "stock", "application_name": "Stock", "sort_order": 5, "is_core": True,
	 "app_slug": "omnexa_core", "workspace_names": ["Stock"]},
	{"application_id": "fixed_assets", "application_name": "Fixed Assets", "sort_order": 6, "is_core": True,
	 "app_slug": "omnexa_fixed_assets", "workspace_names": ["Fixed assets", "Fixed Assets"]},
	{"application_id": "hr", "application_name": "HR", "sort_order": 7, "is_core": True,
	 "app_slug": "omnexa_hr", "workspace_names": ["HR", "Human Resources"]},
	{"application_id": "crm", "application_name": "CRM", "sort_order": 8, "is_core": True,
	 "app_slug": "omnexa_customer_core", "workspace_names": ["CRM"]},
	{"application_id": "projects", "application_name": "Projects", "sort_order": 9, "is_core": True,
	 "app_slug": "omnexa_projects_pm", "workspace_names": ["Projects"]},
	{"application_id": "maintenance", "application_name": "Maintenance", "sort_order": 10, "is_core": True,
	 "app_slug": "erpgenex_maintenance_core", "workspace_names": ["Maintenance", "Maintenance Core"]},
	{"application_id": "commerce", "application_name": "Commerce", "sort_order": 11, "is_core": True,
	 "app_slug": "omnexa_core", "workspace_names": ["Commerce"]},
	{"application_id": "trading", "application_name": "Trading", "sort_order": 12, "is_core": True,
	 "app_slug": "omnexa_trading", "workspace_names": ["Trading"]},
	{"application_id": "manufacturing", "application_name": "Manufacturing", "sort_order": 13, "is_core": True,
	 "app_slug": "omnexa_manufacturing", "workspace_names": ["Manufacturing"]},
	{"application_id": "construction", "application_name": "Construction", "sort_order": 14, "is_core": True,
	 "app_slug": "omnexa_construction", "workspace_names": ["Construction"]},
	{"application_id": "engineering_consulting", "application_name": "Engineering Consulting", "sort_order": 15, "is_core": True,
	 "app_slug": "omnexa_engineering_consulting", "workspace_names": ["Engineering Consulting"]},
	{"application_id": "services", "application_name": "Services", "sort_order": 16, "is_core": True,
	 "app_slug": "omnexa_services", "workspace_names": ["Services"]},
	{"application_id": "finance_engine", "application_name": "Finance Engine", "sort_order": 17, "is_core": True,
	 "app_slug": "omnexa_finance_engine", "workspace_names": ["Finance Engine"]},
	{"application_id": "credit_engine", "application_name": "Credit Engine", "sort_order": 18, "is_core": True,
	 "app_slug": "omnexa_credit_engine", "workspace_names": ["Credit Engine"]},
	{"application_id": "credit_risk", "application_name": "Credit Risk", "sort_order": 19, "is_core": True,
	 "app_slug": "omnexa_credit_risk", "workspace_names": ["Credit Risk"]},
	{"application_id": "consumer_finance", "application_name": "Consumer Finance", "sort_order": 20, "is_core": True,
	 "app_slug": "omnexa_consumer_finance", "workspace_names": ["Consumer Finance"]},
	{"application_id": "sme_microfinance", "application_name": "SME Microfinance", "sort_order": 21, "is_core": True,
	 "app_slug": "omnexa_sme_microfinance", "workspace_names": ["SME Microfinance"]},
	{"application_id": "sme_retail_finance", "application_name": "SME Retail Finance", "sort_order": 22, "is_core": True,
	 "app_slug": "omnexa_sme_retail_finance", "workspace_names": ["SME Retail Finance"]},
	{"application_id": "sme_retail_finance_governance", "application_name": "SME Retail Finance Governance", "sort_order": 23, "is_core": True,
	 "app_slug": "omnexa_sme_retail_finance", "workspace_names": ["SME Retail Finance Governance"]},
	{"application_id": "leasing_finance", "application_name": "Leasing Finance", "sort_order": 24, "is_core": True,
	 "app_slug": "omnexa_leasing_finance", "workspace_names": ["Leasing Finance", "Finance Leasing", "📦 Leasing"]},
	{"application_id": "factoring", "application_name": "Factoring", "sort_order": 25, "is_core": True,
	 "app_slug": "omnexa_factoring", "workspace_names": ["Factoring", "Finance Factoring", "📄 Factoring", "Factoring Governance"]},
	{"application_id": "mortgage_finance", "application_name": "Mortgage Finance", "sort_order": 26, "is_core": True,
	 "app_slug": "omnexa_mortgage_finance", "workspace_names": ["Mortgage Finance", "Finance Mortgage", "🏠 Mortgage"]},
	{"application_id": "vehicle_finance", "application_name": "Vehicle Finance", "sort_order": 27, "is_core": True,
	 "app_slug": "omnexa_vehicle_finance", "workspace_names": ["Vehicle Finance", "Finance Auto", "🚗 Auto Finance"]},
	{"application_id": "asset_insurance", "application_name": "Asset Insurance", "sort_order": 28, "is_core": True,
	 "app_slug": "omnexa_fixed_assets", "workspace_names": ["Asset Insurance"]},
	{"application_id": "operational_risk", "application_name": "Operational Risk", "sort_order": 29, "is_core": True,
	 "app_slug": "omnexa_operational_risk", "workspace_names": ["Operational Risk", "Finance GRC", "🛡️ Operational Risk"]},
	{"application_id": "property_management", "application_name": "Property Management", "sort_order": 30, "is_core": True,
	 "app_slug": "erpgenex_property_mgmt", "workspace_names": ["Property Management"]},
	{"application_id": "real_estate_development", "application_name": "Real Estate Development", "sort_order": 31, "is_core": True,
	 "app_slug": "erpgenex_realestate_dev", "workspace_names": ["Real Estate Development", "RE Development"]},
	{"application_id": "real_estate_sales", "application_name": "Real Estate Sales", "sort_order": 32, "is_core": True,
	 "app_slug": "erpgenex_realestate_sales", "workspace_names": ["Real Estate Sales", "RE Marketing"]},
	{"application_id": "car_rental", "application_name": "Car Rental", "sort_order": 33, "is_core": True,
	 "app_slug": "omnexa_car_rental", "workspace_names": ["Car Rental"]},
	{"application_id": "agriculture", "application_name": "Agriculture", "sort_order": 34, "is_core": True,
	 "app_slug": "omnexa_agriculture", "workspace_names": ["Agriculture"]},
	{"application_id": "healthcare", "application_name": "Healthcare", "sort_order": 35, "is_core": True,
	 "app_slug": "omnexa_healthcare", "workspace_names": ["Healthcare"]},
	{"application_id": "education", "application_name": "Education", "sort_order": 36, "is_core": True,
	 "app_slug": "omnexa_education", "workspace_names": ["Education"]},
	{"application_id": "nursery", "application_name": "Nursery", "sort_order": 37, "is_core": True,
	 "app_slug": "omnexa_nursery", "workspace_names": ["Nursery"]},
	{"application_id": "restaurant", "application_name": "Restaurant", "sort_order": 38, "is_core": True,
	 "app_slug": "omnexa_restaurant", "workspace_names": ["Restaurant"]},
	{"application_id": "hotel_front_office", "application_name": "Hotel Front Office", "sort_order": 39, "is_core": True,
	 "app_slug": "omnexa_tourism", "workspace_names": ["Hotel Front Office"]},
	{"application_id": "tourism", "application_name": "Tourism", "sort_order": 40, "is_core": True,
	 "app_slug": "omnexa_tourism", "workspace_names": ["Tourism"]},
	{"application_id": "ai_employee", "application_name": "AI Employee", "sort_order": 41, "is_core": True,
	 "app_slug": "omnexa_ai_employee", "workspace_names": ["AI Employee"]},
	{"application_id": "alm", "application_name": "ALM", "sort_order": 42, "is_core": True,
	 "app_slug": "omnexa_alm", "workspace_names": ["ALM", "Finance Treasury", "💹 Treasury ALM"]},
	{"application_id": "settings", "application_name": "Settings", "sort_order": 43, "is_core": True,
	 "app_slug": "omnexa_core", "workspace_names": ["Settings"]},
	{"application_id": "admin", "application_name": "Admin", "sort_order": 44, "is_core": True,
	 "app_slug": "omnexa_core", "workspace_names": ["Admin"]},
	{"application_id": "experience", "application_name": "Experience", "sort_order": 45, "is_core": True,
	 "app_slug": "omnexa_experience", "workspace_names": ["Experience"]},
	{"application_id": "user_academy", "application_name": "User Academy", "sort_order": 46, "is_core": True,
	 "app_slug": "omnexa_user_academy", "workspace_names": ["User Academy"]},
]

_UNREGISTERED_SORT = 1000  # installed-but-unregistered desks/apps go to the tail


def _norm_key(value: str | None) -> str:
	"""Normalize a workspace name/title for registry matching (emoji-free, lowercase)."""
	if not value:
		return ""
	# strip leading emoji / symbols
	text = re.sub(r"^[^\w\s]+", "", str(value).strip())
	return re.sub(r"\s+", " ", text).strip().lower()


_NAME_INDEX: dict[str, dict] | None = None
_SLUG_INDEX: dict[str, dict] | None = None


def _indexes() -> tuple[dict[str, dict], dict[str, dict]]:
	global _NAME_INDEX, _SLUG_INDEX
	if _NAME_INDEX is None:
		_name: dict[str, dict] = {}
		_slug: dict[str, dict] = {}
		for entry in APP_NAVIGATION_REGISTRY:
			for ws in entry.get("workspace_names") or []:
				_name.setdefault(_norm_key(ws), entry)
			slug = entry.get("app_slug")
			if slug:
				# first entry wins for shared slugs (e.g. omnexa_core, omnexa_tourism)
				_slug.setdefault(slug, entry)
		_NAME_INDEX, _SLUG_INDEX = _name, _slug
	return _NAME_INDEX, _SLUG_INDEX


def registry_entry_for_workspace(page: dict) -> dict | None:
	"""Match a sidebar page dict to a registry entry by workspace name/title."""
	name_idx, _ = _indexes()
	for key in (page.get("name"), page.get("title"), page.get("label")):
		entry = name_idx.get(_norm_key(key))
		if entry:
			return entry
	return None


def registry_entry_for_app(app_slug: str | None) -> dict | None:
	_, slug_idx = _indexes()
	return slug_idx.get(app_slug or "")


def _workspace_app_slug(page: dict) -> str | None:
	"""Resolve owning app slug for a workspace page (module -> Module Def -> app)."""
	try:
		from omnexa_core.omnexa_core.app_visibility import _workspace_app_slug as _impl

		return _impl(page)
	except Exception:
		return None


def order_key_for_page(page: dict, parent_keys: dict[str, tuple] | None = None) -> tuple:
	"""Return a stable sort key (order, is_child, sequence) for a sidebar page.

	Child pages (parent_page set) inherit their parent's official order so they
	stay nested under it; unregistered desks sort to the tail by sequence.
	"""
	parent = (page.get("parent_page") or "").strip()
	if parent and parent_keys:
		pkey = parent_keys.get(parent)
		if pkey:
			return (pkey[0], 1, _seq(page))

	entry = registry_entry_for_workspace(page)
	if entry is None:
		app = _workspace_app_slug(page)
		entry = registry_entry_for_app(app)
	order = int(entry["sort_order"]) if entry else _UNREGISTERED_SORT
	return (order, 0 if not parent else 1, _seq(page))


def _seq(page: dict) -> float:
	try:
		return float(page.get("sequence_id") or 0)
	except (TypeError, ValueError):
		return 0.0


def order_sidebar_pages(pages: list[dict]) -> list[dict]:
	"""Sort sidebar pages by the official navigation order.

	Stable: equal keys keep the incoming (sequence_id) order. Children follow
	their parent's slot. Unregistered installed desks go to the tail.
	"""
	if not pages:
		return pages
	# first pass: keys for all pages (parents resolve before children)
	by_name = { (p.get("name") or ""): p for p in pages }
	parent_keys: dict[str, tuple] = {}
	for p in pages:
		parent = (p.get("parent_page") or "").strip()
		if not parent:
			parent_keys[p.get("name") or ""] = order_key_for_page(p)
	# second pass: children inherit parent key
	def _key(p):
		parent = (p.get("parent_page") or "").strip()
		if parent:
			pk = parent_keys.get(parent)
			if pk:
				return (pk[0], 1, _seq(p))
		return order_key_for_page(p)

	return sorted(pages, key=_key)


def order_apps(launcher_apps: list[dict]) -> list[dict]:
	"""Sort the /apps launcher list by the official app order.

	Unregistered installed apps keep their relative order at the tail.
	"""
	if not launcher_apps:
		return launcher_apps

	def _key(app: dict):
		entry = registry_entry_for_app(app.get("name"))
		order = int(entry["sort_order"]) if entry else _UNREGISTERED_SORT
		return (order, (app.get("title") or app.get("name") or "").lower())

	return sorted(launcher_apps, key=_key)


def get_navigation_registry_state() -> dict:
	"""Registry snapshot for admin/diagnostics (System Manager only)."""
	frappe.only_for("System Manager")
	installed = set(frappe.get_installed_apps() or [])
	rows = []
	for entry in APP_NAVIGATION_REGISTRY:
		slug = entry.get("app_slug")
		rows.append(
			{
				"application_id": entry["application_id"],
				"application_name": entry["application_name"],
				"sort_order": entry["sort_order"],
				"app_slug": slug,
				"is_installed": bool(slug and slug in installed),
				"route": "/app/" + _norm_key(entry["application_name"]).replace(" ", "-"),
			}
		)
	return {"order_source": "omnexa_core.app_navigation_registry", "count": len(rows), "apps": rows}
