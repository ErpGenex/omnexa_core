# i18n:managed-catalog — bilingual/regional catalog; UI via ar.csv
# Copyright (c) 2026, ErpGenEx
"""Single source of truth for desk sidebar sector grouping.

Workspaces listed here are nested under their sector parent via ``parent_page``.
Workspaces **not** listed remain at their current sidebar position (never removed).
"""

from __future__ import annotations

import frappe

from omnexa_core.omnexa_core.app_uninstall_groups import APP_UNINSTALL_GROUPS

# Sector parent workspace title (= Workspace.name for autoname workspaces).
# Updated to match Marketplace category groups with Arabic labels
SECTOR_DEFINITIONS: dict[str, dict] = {
	"core_infra": {
		"order": 10,
		"label": "Core & Infrastructure",
		"sidebar_label": "Core",
		"label_ar": "الأساسية والبنية التحتية",
		"purpose": "Core ERP, Accounting, Settings, Backup, Theme",
		"icon": "accounting",
		"parent_workspace": "Core & Infrastructure",
		"workspaces": [
			"Accounting",
			"Sell",
			"Buy",
			"Stock",
			"Fixed Assets",
			"Fixed assets",
			"Settings",
			"Commerce",
			"Theme Manager",
		],
	},
	"accounting_finance": {
		"order": 20,
		"label": "Accounting & Finance",
		"sidebar_label": "Finance",
		"label_ar": "المحاسبة والمالية",
		"purpose": "Banking, lending, credit, risk and finance verticals",
		"icon": "loan",
		"parent_workspace": "Accounting & Finance",
		"workspaces": [],  # children managed by finance_group_sidebar.py
		"managed_by": "finance_group_sidebar",
	},
	"operations_industry": {
		"order": 30,
		"label": "Operations & Industry",
		"sidebar_label": "Operations",
		"label_ar": "العمليات والصناعة",
		"purpose": "Manufacturing, Construction, Trading, Services, Mobility",
		"icon": "quantity-1",
		"parent_workspace": "Operations & Industry",
		"workspaces": [
			"Construction",
			"Agriculture",
			"Manufacturing",
			"Trading",
			"Car Rental",
		],
	},
	"engineering_projects": {
		"order": 40,
		"label": "Engineering & Projects",
		"sidebar_label": "Engineering",
		"label_ar": "الهندسة والمشاريع",
		"purpose": "Engineering, projects, document control and workflow",
		"icon": "projects",
		"parent_workspace": "Engineering & Projects",
		"workspaces": [
			"projects",
			"Maintenance Core",
			"Document Control",
			"Engineering Consulting",
		],
	},
	"real_estate": {
		"order": 50,
		"label": "Real Estate",
		"sidebar_label": "Realty",
		"label_ar": "العقارات",
		"purpose": "Property, development, sales and regulatory",
		"icon": "assets",
		"parent_workspace": "Real Estate",
		"workspaces": [
			"Property Management",
			"RE Marketing",
			"RE Development",
		],
	},
	"education_healthcare": {
		"order": 60,
		"label": "Education & Healthcare",
		"sidebar_label": "Education",
		"label_ar": "التعليم والصحة",
		"purpose": "Healthcare, education and nursery",
		"icon": "healthcare",
		"parent_workspace": "Education & Healthcare",
		"workspaces": [
			"Healthcare",
			"Education",
			"Nursery",
		],
	},
	"specialized_services": {
		"order": 70,
		"label": "Specialized Services",
		"sidebar_label": "Services",
		"label_ar": "الخدمات المتخصصة",
		"purpose": "Tourism, restaurant and hospitality",
		"icon": "support",
		"parent_workspace": "Specialized Services",
		"workspaces": [
			"Tourism",
			"Restaurant",
			"Hotel Front Office",
		],
	},
	"it_intelligence": {
		"order": 80,
		"label": "IT & Intelligence",
		"sidebar_label": "IT",
		"label_ar": "تقنية المعلومات والذكاء الاصطناعي",
		"purpose": "AI platform, intelligence, EDMS and integrations",
		"icon": "workflow",
		"parent_workspace": "IT & Intelligence",
		"workspaces": [
			"AI Employee",
			"Integrations Hub",
			"Integrations",
		],
	},
	"hr_customer": {
		"order": 90,
		"label": "Human Resources",
		"sidebar_label": "HR",
		"label_ar": "الموارد البشرية",
		"purpose": "HR, payroll, attendance, recruitment and employee lifecycle",
		"icon": "hr",
		"parent_workspace": "Human Resources",
		"workspaces": [
			"HR",
		],
	},
	"customer_experience": {
		"order": 95,
		"label": "Customer Experience",
		"sidebar_label": "Customers",
		"label_ar": "العملاء",
		"purpose": "CRM, customer portals and experience",
		"icon": "customer",
		"parent_workspace": "Customer Experience",
		"workspaces": [
			"CRM",
			"Experience",
		],
	},
	"compliance_audit": {
		"order": 100,
		"label": "Compliance & Audit",
		"sidebar_label": "Compliance",
		"label_ar": "الامتثال والتدقيق",
		"purpose": "Audit, reporting, compliance and e-invoice",
		"icon": "permission",
		"parent_workspace": "Compliance & Audit",
		"workspaces": [
			"Statutory Audit",
			"Audit",
			"E-Invoice",
			"Electronic Archive",
			"Tax Countries",
		],
	},
	"platform_administration": {
		"order": 110,
		"label": "Platform & Administration",
		"sidebar_label": "Admin",
		"label_ar": "المنصة والإدارة",
		"purpose": "SaaS, marketplace, legal and admin tools",
		"icon": "setting-gear",
		"parent_workspace": "Platform & Administration",
		"workspaces": [
			"Demo Studio",
			"ERPGenex SaaS",
			"Legal",
			"Marketplace",
			"Users",
			"Website",
			"Tools",
			"Build",
			"Admin",
		],
	},
}

# Flat-sidebar groups: in flat mode every workspace sits at sidebar root except
# these two comprehensive groups — Settings (everything settings-related) and
# Admin (everything administrator-related).
FLAT_SIDEBAR_GROUPS: dict[str, list[str]] = {
	"Settings": [
		"Theme Manager",
		"Theme 0426",
		"Website",
		"Build",
		"Integrations",
		"Integrations Hub",
		"Tax Countries",
		"Setup Intelligence",
		"Intelligence Core",
		"Reporting Compliance",
		"N8N Bridge",
	],
	"Admin": [
		"Tools",
		"Users",
		"Audit",
		"Legal",
		"Electronic Archive",
		"Demo Studio",
		"ERPGenex SaaS",
		"SaaS Manager",
		"Marketplace",
		"Backup",
		"Platform Integrations",
		"Workflow Engine",
		"engineering-consulting",
		"E-Invoice",
		"ZATCA",
		"Tax Officer Dashboard",
	],
}

# Core ERP main menus — pinned to the top of the flat sidebar, in this order.
FLAT_SIDEBAR_CORE_ORDER: list[str] = [
	"Dashboard Home",
	"Accounting",
	"Sell",
	"Buy",
	"Stock",
	"Fixed assets",
	"HR",
	"CRM",
	"Experience",
]

# ---------------------------------------------------------------------------
# Official Application Navigation Order (central, version-controlled).
# Single flat list — no groups/submenus. Each entry maps an official
# Application ID to the Workspace name(s) that may represent it.
# Apps not installed on a site are skipped automatically; installed apps
# missing from this list are appended at the end (pending review).
# ---------------------------------------------------------------------------
OFFICIAL_APP_NAVIGATION_ORDER: list[tuple[str, str, tuple[str, ...]]] = [
	("dashboard", "Dashboard", ("Dashboard Home",)),
	("accounting", "Accounting", ("Accounting", "📒 Accounting")),
	("sell", "Sell", ("Sell",)),
	("buy", "Buy", ("Buy",)),
	("stock", "Stock", ("Stock",)),
	("fixed_assets", "Fixed Assets", ("Fixed assets", "Fixed Assets")),
	("hr", "HR", ("HR", "Human Resources")),
	("crm", "CRM", ("CRM",)),
	("projects", "Projects", ("projects", "Projects")),
	("maintenance", "Maintenance", ("Maintenance Core", "Maintenance")),
	("commerce", "Commerce", ("Commerce",)),
	("trading", "Trading", ("Trading",)),
	("manufacturing", "Manufacturing", ("Manufacturing",)),
	("construction", "Construction", ("Construction",)),
	("engineering_consulting", "Engineering Consulting", ("Engineering Consulting", "engineering-consulting")),
	("services", "Services", ("Services",)),
	("finance_engine", "Finance Engine", ("Finance Engine", "Finance GRC")),
	("credit_engine", "Credit Engine", ("Credit Engine",)),
	("credit_risk", "Credit Risk", ("Credit Risk", "📈 Credit Risk")),
	("consumer_finance", "Consumer Finance", ("Consumer Finance", "Finance Consumer", "🛒 Consumer Lending")),
	("sme_microfinance", "SME Microfinance", ("SME Microfinance", "Finance Microfinance", "🤝 Microfinance Field")),
	("sme_retail_finance", "SME Retail Finance", ("SME Retail Finance", "Finance SME", "🏪 SME Finance")),
	("sme_retail_finance_gov", "SME Retail Finance Governance", ("SME Retail Finance Governance",)),
	("leasing_finance", "Leasing Finance", ("Leasing Finance", "Finance Leasing", "📦 Leasing")),
	("factoring", "Factoring", ("Factoring", "Finance Factoring", "📄 Factoring")),
	("mortgage_finance", "Mortgage Finance", ("Mortgage Finance", "Finance Mortgage", "🏠 Mortgage")),
	("vehicle_finance", "Vehicle Finance", ("Vehicle Finance", "Finance Auto", "🚗 Auto Finance")),
	("asset_insurance", "Asset Insurance", ("Asset Insurance",)),
	("operational_risk", "Operational Risk", ("Operational Risk", "🛡️ Operational Risk")),
	("property_management", "Property Management", ("Property Management",)),
	("real_estate_development", "Real Estate Development", ("RE Development", "Real Estate Development")),
	("real_estate_sales", "Real Estate Sales", ("RE Marketing", "Real Estate Sales")),
	("car_rental", "Car Rental", ("Car Rental",)),
	("agriculture", "Agriculture", ("Agriculture",)),
	("healthcare", "Healthcare", ("Healthcare",)),
	("education", "Education", ("Education",)),
	("nursery", "Nursery", ("Nursery",)),
	("restaurant", "Restaurant", ("Restaurant",)),
	("hotel_front_office", "Hotel Front Office", ("Hotel Front Office",)),
	("tourism", "Tourism", ("Tourism",)),
	("ai_employee", "AI Employee", ("AI Employee",)),
	("alm", "ALM", ("ALM", "Treasury ALM", "💹 Treasury ALM")),
	("settings", "Settings", ("Settings",)),
	("admin", "Admin", ("Admin",)),
	("experience", "Experience", ("Experience",)),
	("user_academy", "User Academy", ("User Academy",)),
]


def resolve_official_app_workspace(candidates: tuple[str, ...]) -> str | None:
	"""First existing Workspace name among an official app's candidates."""
	for name in candidates:
		resolved = resolve_workspace_name(name)
		if resolved:
			return resolved
	return None

# Never reparent — preserve intentional sub-nesting (e.g. Fixed Assets → Asset Insurance).
PRESERVE_EXISTING_PARENT: frozenset[str] = frozenset(
	{
		"Asset Insurance",
	}
)

# Always stay at sidebar root.
ALWAYS_ROOT_WORKSPACES: frozenset[str] = frozenset(
	{
		"Dashboard Home",
		"Welcome Workspace",
		"Home",
	}
)

# Hide from desk sidebar (duplicate title or superseded by another workspace).
SIDEBAR_HIDDEN_WORKSPACES: frozenset[str] = frozenset(
	{
		# title=Settings duplicates the canonical Settings workspace.
		"Core",
		# Sector hub superseded by Core & Infrastructure grouping.
		"Core ERP",
		# Legacy group container — superseded by flat Admin/Settings groups.
		"Governance",
	}
)

# Legacy alias — re-exported by business_categories.py
BUSINESS_CATEGORIES = {
	sector_id: {
		"order": spec["order"],
		"label": spec["label"],
		"purpose": spec["purpose"],
		"workspaces": list(spec.get("workspaces") or []),
	}
	for sector_id, spec in SECTOR_DEFINITIONS.items()
}


def _workspace_name_variants(name: str) -> tuple[str, ...]:
	name = (name or "").strip()
	if not name:
		return ()
	if name == "Fixed Assets":
		return ("Fixed Assets", "Fixed assets")
	if name.lower() == "projects":
		return ("projects", "Projects")
	return (name,)


def resolve_workspace_name(name: str) -> str | None:
	for candidate in _workspace_name_variants(name):
		if frappe.db.exists("Workspace", candidate):
			return candidate
	return None


def flat_sidebar_enabled() -> bool:
	"""Flat desk sidebar mode — all workspaces at root, no sector groups.

	Default on: the sidebar lists every workspace directly in
	``sequence_id`` order with only the Settings and Admin groups.
	Set ``omnexa_flat_sidebar = false`` in site_config.json to restore
	sector grouping.
	"""
	try:
		return bool(frappe.conf.get("omnexa_flat_sidebar", True))
	except Exception:
		return True


def get_sector_sidebar_title(spec: dict) -> str:
	return (spec.get("sidebar_label") or spec.get("label") or spec.get("parent_workspace") or "").strip()


def get_sector_legacy_titles(spec: dict) -> list[str]:
	"""Previous sidebar titles that may still be stored in ``parent_page``."""
	sidebar = get_sector_sidebar_title(spec)
	legacy: list[str] = []
	for key in ("parent_workspace", "label"):
		val = (spec.get(key) or "").strip()
		if val and val != sidebar and val not in legacy:
			legacy.append(val)
	return legacy


def get_sector_parent_page_token(spec: dict) -> str:
	"""Sidebar ``parent_page`` token — must match the parent workspace ``title`` (same as ``name``)."""
	return (spec.get("parent_workspace") or "").strip()


def get_sector_parent_titles() -> list[str]:
	"""Workspace names used as sector parent headers in the desk sidebar."""
	out: list[str] = []
	for spec in sorted(SECTOR_DEFINITIONS.values(), key=lambda s: s["order"]):
		parent = get_sector_parent_page_token(spec)
		if parent and parent not in out:
			out.append(parent)
	# Finance verticals are nested by finance_group_sidebar under this hub;
	# it is a sector group for empty-group hiding even though it has no
	# static workspace list here.
	if "Finance Group" not in out:
		out.append("Finance Group")
	# Legacy sector hub names superseded by the regrouped parents above.
	# They stay recognized so an empty leftover hub is still hidden from
	# the desk sidebar instead of appearing as a stray empty group.
	legacy = {
		"Core ERP",
		"Projects & Services",
		"Audit & Compliance",
		"Construction & Engineering",
		"Trading & Manufacturing",
		"Industry Solutions",
		"AI & Intelligence",
		"Documents & Integration",
	}
	for name in sorted(legacy):
		if name not in out:
			out.append(name)
	return out


def get_sector_parent_title_map() -> dict[str, str]:
	"""Workspace.name → short sidebar title."""
	out: dict[str, str] = {}
	for spec in SECTOR_DEFINITIONS.values():
		parent = (spec.get("parent_workspace") or "").strip()
		if parent:
			out[parent] = get_sector_sidebar_title(spec)
	return out


def get_workspace_sector(workspace_name: str) -> str | None:
	resolved = resolve_workspace_name(workspace_name) or workspace_name
	for sector_id, spec in SECTOR_DEFINITIONS.items():
		if spec.get("managed_by"):
			continue
		for ws in spec.get("workspaces") or []:
			if resolve_workspace_name(ws) == resolved or ws == resolved:
				return sector_id
	return None


def build_workspace_sector_map() -> dict[str, str]:
	"""Map resolved Workspace.name → sector parent ``parent_page`` token."""
	mapping: dict[str, str] = {}
	for sector_id, spec in SECTOR_DEFINITIONS.items():
		if spec.get("managed_by"):
			continue
		parent = get_sector_parent_page_token(spec)
		if not parent:
			continue
		for ws in spec.get("workspaces") or []:
			resolved = resolve_workspace_name(ws)
			if resolved and resolved not in mapping:
				mapping[resolved] = parent
	return mapping


def build_workspace_sector_order_map() -> dict[str, tuple[str, float]]:
	"""Map resolved Workspace.name → (sector parent ``parent_page`` token, child order index)."""
	mapping: dict[str, tuple[str, float]] = {}
	for sector_id, spec in sorted(SECTOR_DEFINITIONS.items(), key=lambda s: s[1]["order"]):
		if spec.get("managed_by"):
			continue
		parent = get_sector_parent_page_token(spec)
		if not parent:
			continue
		for idx, ws in enumerate(spec.get("workspaces") or [], start=1):
			resolved = resolve_workspace_name(ws)
			if resolved and resolved not in mapping:
				mapping[resolved] = (parent, float(idx))
	return mapping


def get_uninstall_group_labels() -> dict[str, str]:
	return {key: spec.get("label") or key for key, spec in APP_UNINSTALL_GROUPS.items()}


@frappe.whitelist()
def get_sector_definitions() -> dict:
	result = {}
	for sector_id, spec in SECTOR_DEFINITIONS.items():
		result[sector_id] = {
			"order": spec["order"],
			"label": get_sector_sidebar_title(spec),
			"label_full": spec.get("label") or get_sector_sidebar_title(spec),
			"label_ar": spec.get("label_ar") or spec["label"],
			"purpose": spec["purpose"],
			"icon": spec.get("icon") or "folder-normal",
			"parent_workspace": spec.get("parent_workspace") or "",
			"workspaces": list(spec.get("workspaces") or []),
			"managed_by": spec.get("managed_by") or "",
		}
	return result
