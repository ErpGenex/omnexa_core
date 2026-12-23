# Copyright (c) 2026, ErpGenEx
"""T1.4 — Unified activity catalog mapping.

Read-through bridge between the 4 legacy activity naming systems and the
canonical ``Activity`` DocType records. No behaviour change: existing code keeps
using its own keys; this module only *resolves* them to canonical activities.

Legacy systems covered:
  1. ``activity_registry.ACTIVITIES`` keys (Company.business_activity values)
  2. ``app_visibility.COMPANY_ACTIVITY_ALLOWED`` keys
  3. ``activity_labels.ACTIVITY_I18N`` keys
  4. ``vertical_workcenter.registry.VERTICAL_WORKCENTER_REGISTRY`` slugs
  5. ``app_activity.activity_for_app`` marketplace labels
  6. ``sector_registry.SECTOR_DEFINITIONS`` ids (UI grouping sectors)
"""

from __future__ import annotations

import frappe

# Canonical Activity DocType names (tabActivity.name).
CANONICAL_ACTIVITIES: tuple[str, ...] = (
	"general",
	"Education",
	"construction",
	"engineering_consulting",
	"hotel_assets",
	"financial_services",
	"statutory_audit",
	"legal",
	"healthcare",
	"trading",
	"pharma_trading",
	"manufacturing",
	"agriculture",
	"tourism",
	"bakeries",
	"services",
	"real_estate",
)

# legacy key (any system, any case/spacing variant) → canonical Activity name.
LEGACY_ACTIVITY_ALIASES: dict[str, str] = {
	# --- system 1/2/3: Company.business_activity + registry + i18n keys ---
	"general": "general",
	"healthcare": "healthcare",
	"education": "Education",
	"construction": "construction",
	"engineering consulting": "engineering_consulting",
	"financial services": "financial_services",
	"trading": "trading",
	"pharma trading": "pharma_trading",
	"manufacturing": "manufacturing",
	"agriculture": "agriculture",
	"tourism": "tourism",
	"hotel assets": "hotel_assets",
	"bakeries": "bakeries",
	"services": "services",
	"legal": "legal",
	"real estate": "real_estate",
	"statutory audit": "statutory_audit",
	# --- system 4: vertical workcenter slugs ---
	"finance": "financial_services",
	"finance-engine": "financial_services",
	"accounting": "financial_services",
	"hr": "general",
	"car-rental": "tourism",
	"nursery": "Education",
	"fixed-assets": "hotel_assets",
	"projects-pm": "general",
	"property-mgmt": "real_estate",
	"realestate-dev": "real_estate",
	"realestate-sales": "real_estate",
	"maintenance-core": "real_estate",
	"restaurant": "bakeries",
	# --- system 5: app_activity marketplace labels (finance/accounting/audit/etc.
	# already mapped above with identical targets) ---
	"risk": "financial_services",
	"mobility": "tourism",
	"leasing": "financial_services",
	"mortgage": "financial_services",
	"factoring": "financial_services",
	"consumer": "financial_services",
	"alm": "financial_services",
	"einvoice": "financial_services",
	"fixed": "hotel_assets",
	"reporting": "general",
	"customer": "trading",
	"projects": "general",
	"engineering": "engineering_consulting",
	"setup": "general",
	"experience": "general",
	"bridge": "general",
	"erpgenex": "general",
	# --- system 6: sector_registry UI grouping sectors → nearest business activity ---
	"core_infra": "general",
	"core infra": "general",
	"accounting_finance": "financial_services",
	"accounting finance": "financial_services",
	"operations_industry": "general",
	"operations industry": "general",
	"engineering_projects": "engineering_consulting",
	"engineering projects": "engineering_consulting",
	"real_estate": "real_estate",
	"real estate sector": "real_estate",
	"education_healthcare": "Education",
	"education healthcare": "Education",
	"specialized_services": "services",
	"specialized services": "services",
	"it_intelligence": "general",
	"it intelligence": "general",
	"hr_customer": "general",
	"hr customer": "general",
	"compliance_audit": "statutory_audit",
	"compliance audit": "statutory_audit",
	"platform_administration": "general",
	"platform administration": "general",
}


def _normalize_key(raw: str | None) -> str:
	"""Normalize any legacy spelling to a lookup key (lower, strip, unify separators)."""
	if not raw:
		return ""
	key = str(raw).strip().lower()
	for sep in ("_", "-", "/"):
		key = key.replace(sep, " ")
	return " ".join(key.split())


# Alias dict keys normalized once so lookups are separator/case-insensitive.
_ALIASES_NORM: dict[str, str] = {
	_normalize_key(k): v for k, v in LEGACY_ACTIVITY_ALIASES.items()
}


def canonical_activity(raw: str | None) -> str:
	"""Resolve any legacy activity label/slug to a canonical ``Activity`` name.

	Returns the canonical name when the Activity record exists on this site,
	otherwise falls back to ``"general"``. Never raises.
	"""
	key = _normalize_key(raw)
	if not key:
		return "general"
	# An existing Activity record always wins — dynamic/custom activities
	# (SIM-A1, COF-MFG, …) must never collapse into the "general" fallback.
	# ``get_value`` returns the stored name, so case variants resolve too.
	if raw:
		try:
			actual = frappe.db.get_value("Activity", raw, "name")
			if actual:
				return actual
		except Exception:
			pass
	# exact canonical match first (covers snake_case DB names directly)
	for name in CANONICAL_ACTIVITIES:
		if _normalize_key(name) == key and frappe.db.exists("Activity", name):
			return name
	alias = _ALIASES_NORM.get(key)
	if alias and frappe.db.exists("Activity", alias):
		return alias
	return "general"


def activity_catalog_map() -> dict[str, str]:
	"""Full legacy-key → canonical-Activity map for audit/reporting."""
	return {k: canonical_activity(k) for k in sorted(LEGACY_ACTIVITY_ALIASES)}


def unmapped_canonical_activities() -> list[str]:
	"""Canonical activities with no incoming legacy alias (coverage check)."""
	mapped = set(LEGACY_ACTIVITY_ALIASES.values())
	return [a for a in CANONICAL_ACTIVITIES if a not in mapped]


@frappe.whitelist()
def activity_catalog_report() -> dict:
	"""Read-only audit: legacy keys, their canonical targets, coverage gaps."""
	installed = set(frappe.get_installed_apps() or [])
	existing = {a for a in CANONICAL_ACTIVITIES if frappe.db.exists("Activity", a)}
	return {
		"canonical_total": len(CANONICAL_ACTIVITIES),
		"canonical_existing": sorted(existing),
		"canonical_missing": sorted(set(CANONICAL_ACTIVITIES) - existing),
		"alias_count": len(LEGACY_ACTIVITY_ALIASES),
		"unmapped_canonical": unmapped_canonical_activities(),
		"aliases": activity_catalog_map(),
		"installed_apps": sorted(installed),
	}
