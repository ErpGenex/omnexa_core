# Copyright (c) 2026, ErpGenEx
"""Desk visibility doctor — scan installed apps and repair sidebar visibility.

Guarantees: every installed app that owns desk content appears in the sidebar.
Repairs ``is_hidden`` workspaces owned by installed apps (unhide + backfill
shortcut content when the desk is an empty shell), and creates a minimal
workspace for installed apps that own no workspace at all.

Deliberately NOT touched:
- workspaces hidden manually via ``desk_hidden_apps`` (Marketplace Hide toggle)
- workspaces hidden by the company activity filter (business scoping)
- sector parent stubs and ``* Governance`` stub workspaces
"""

from __future__ import annotations

import json
import re

import frappe
from frappe import _

from omnexa_core.omnexa_core.app_visibility import (
	_workspace_app_slug,
	get_hidden_desk_apps,
)

_SKIP_APPS = {"frappe"}
_CONTENT_TYPES = {"shortcut", "card", "chart", "number_card", "quick_list"}
_MAX_SHORTCUTS = 8


def _module_app_map() -> dict[str, str]:
	"""module name -> owning app slug (Module Def first, then module_app)."""
	mapping: dict[str, str] = {}
	for row in frappe.get_all("Module Def", fields=["name", "app_name"], ignore_permissions=True):
		if row.app_name:
			mapping[row.name] = row.app_name
	try:
		frappe.setup_module_map()
		for module, app in (getattr(frappe.local, "module_app", None) or {}).items():
			mapping.setdefault(module, app)
	except Exception:
		pass
	return mapping


def _workspace_owners(page: dict, mod_app: dict[str, str]) -> set[str]:
	owners: set[str] = set()
	module = (page.get("module") or "").strip()
	if module:
		app = mod_app.get(module)
		if app:
			owners.add(app)
	try:
		app = _workspace_app_slug(page)
		if app:
			owners.add(app)
	except Exception:
		pass
	return owners


def _norm_title(value: str) -> str:
	text = re.sub(r"^[^\w\u0600-\u06FF]+", "", (value or "").strip()).lower()
	return re.sub(r"\s+", " ", text).strip()


def _content_kinds(content) -> set[str]:
	try:
		items = json.loads(content) if isinstance(content, str) else (content or [])
	except Exception:
		return set()
	return {i.get("type") for i in items if isinstance(i, dict)}


def _is_stub_workspace(page: dict, sector_titles: set[str]) -> bool:
	"""Sector parents and governance shells are intentional stubs — never revive."""
	title = (page.get("title") or page.get("label") or page.get("name") or "").strip()
	name = (page.get("name") or "").strip()
	if title in sector_titles or name in sector_titles:
		return True
	return "governance" in name.lower()


def _shortcut_picks(module: str) -> list[tuple[str, str, str]]:
	"""(doctype, shortcut_type, label) picks for a module — DocTypes then Pages."""
	picks: list[tuple[str, str, str]] = []
	skipped = {"DocType", "DocField", "Module Def", "Workspace", "Workspace Shortcut"}
	for dt in frappe.get_all(
		"DocType",
		filters={"module": module, "istable": 0, "issingle": 0},
		fields=["name"],
		order_by="name",
		limit=200,
	):
		if dt.name in skipped:
			continue
		picks.append((dt.name, "DocType", dt.name))
		if len(picks) >= _MAX_SHORTCUTS:
			break
	if len(picks) < _MAX_SHORTCUTS:
		for page in frappe.get_all(
			"Page",
			filters={"module": module},
			fields=["name", "title"],
			order_by="name",
			limit=50,
		):
			picks.append((page.name, "Page", page.title or page.name))
			if len(picks) >= _MAX_SHORTCUTS:
				break
	return picks[:_MAX_SHORTCUTS]


def _best_module_for_app(app: str, mod_app: dict[str, str]) -> str | None:
	"""Module owned by the app with the most desk content (DocTypes + Pages)."""
	modules = [name for name, owner in mod_app.items() if owner == app]
	if not modules:
		return None
	best, best_score = None, -1
	for mod in modules:
		if not frappe.db.exists("Module Def", mod):
			continue
		score = frappe.db.count("DocType", {"module": mod, "istable": 0}) + frappe.db.count(
			"Page", {"module": mod}
		)
		if score > best_score:
			best, best_score = mod, score
	return best


def _app_display_name(app: str) -> str:
	try:
		from omnexa_core.omnexa_core.marketplace import _app_display_meta

		title, _desc = _app_display_meta(app)
		if title:
			return title
	except Exception:
		pass
	return app.replace("_", " ").replace("-", " ").title()


_APP_ICONS = {
	"omnexa_n8n_bridge": "integration",
	"omnexa_theme_manager": "customization",
	"erpgenex_theme_0426": "customization",
	"omnexa_intelligence_core": "es-line-zap",
	"omnexa_setup_intelligence": "setting-gear",
	"omnexa_reporting_compliance": "es-line-reports",
	"omnexa_backup": "es-line-cloud",
	"omnexa_eng_workflow_engine": "workflow",
	"omnexa_eng_platform_integrations": "link-url",
	"omnexa_user_academy": "es-line-book",
}

_BRAND_PREFIXES = ("omnexa_eng_", "erpgenex_", "omnexa_", "eng_")
_ACRONYMS = {"n8n": "N8N", "saas": "SaaS", "ai": "AI", "hr": "HR", "it": "IT"}


def _clean_app_base(app: str) -> str:
	"""Sidebar-friendly name — strips omnexa_/erpgenex_/eng_ brand prefixes."""
	slug = app.strip().lower()
	changed = True
	while changed:
		changed = False
		for prefix in _BRAND_PREFIXES:
			if slug.startswith(prefix):
				slug = slug[len(prefix):]
				changed = True
	words = [_ACRONYMS.get(w, w) for w in slug.replace("-", "_").split("_") if w]
	return " ".join(w.capitalize() if w.islower() else w for w in words) or app


def _ensure_desk_content(doc, module: str) -> int:
	"""Backfill shortcut blocks + child rows when the workspace content is a shell."""
	try:
		blocks = json.loads(doc.content) if isinstance(doc.content, str) else (doc.content or [])
	except Exception:
		blocks = []
	kinds = {b.get("type") for b in blocks if isinstance(b, dict)}
	if kinds & _CONTENT_TYPES:
		return 0
	picks = _shortcut_picks(module)
	if not picks:
		return 0
	base = frappe.scrub(doc.name)
	for idx, (link_to, typ, label) in enumerate(picks):
		doc.append("shortcuts", {"type": typ, "link_to": link_to, "label": label})
		blocks.append(
			{
				"id": f"{base}-fix-sc-{idx}",
				"type": "shortcut",
				"data": {"shortcut_name": label, "col": 4},
			}
		)
	doc.content = json.dumps(blocks)
	return len(picks)


def _workspace_write_flags():
	"""Allow System Managers without the Workspace Manager role to repair desks.

	``disable_saving_as_public()`` skips the public-workspace role check and the
	developer-mode export — both undesirable inside this repair endpoint.
	"""
	class _Flags:
		def __enter__(self):
			self._prev = frappe.flags.in_patch
			frappe.flags.in_patch = True
			return self

		def __exit__(self, *exc):
			frappe.flags.in_patch = self._prev
			return False

	return _Flags()


def _route_name_free(name: str) -> bool:
	"""Mirror frappe.desk.utils.validate_route_conflict for candidate names."""
	slug = name.lower().replace(" ", "-")
	for doctype in ("Page", "Workspace", "DocType"):
		if frappe.db.exists(doctype, slug) or frappe.db.exists(doctype, name):
			return False
	return True


def _create_app_workspace(app: str, mod_app: dict[str, str]) -> dict | None:
	"""Create a minimal visible workspace for an installed app with no desk."""
	module = _best_module_for_app(app, mod_app)
	if not module:
		return None
	picks = _shortcut_picks(module)
	if not picks:
		return None

	base = _clean_app_base(app)
	name = base
	counter = 2
	while frappe.db.exists("Workspace", name) or not _route_name_free(name):
		name = f"{base} {counter}"
		counter += 1
	title = name

	slug = frappe.scrub(name)
	blocks = [
		{
			"id": f"{slug}-header",
			"type": "header",
			"data": {"text": f'<span class="h4"><b>{title}</b></span>', "col": 12},
		},
		{
			"id": f"{slug}-card",
			"type": "card",
			"data": {"card_name": title, "col": 12},
		},
	]
	for idx, (_link_to, _typ, label) in enumerate(picks):
		blocks.append(
			{
				"id": f"{slug}-sc-{idx}",
				"type": "shortcut",
				"data": {"shortcut_name": label, "col": 4},
			}
		)

	doc = frappe.get_doc(
		{
			"doctype": "Workspace",
			"name": name,
			"label": title,
			"title": title,
			"module": module,
			"public": 1,
			"is_hidden": 0,
			"icon": _APP_ICONS.get(app, "es-line-all-apps"),
			"parent_page": "",
			"sequence_id": 55.0,
			"content": json.dumps(blocks),
		}
	)
	for link_to, typ, label in picks:
		doc.append("shortcuts", {"type": typ, "link_to": link_to, "label": label})
	doc.flags.ignore_permissions = True
	with _workspace_write_flags():
		doc.insert(ignore_permissions=True)
	return {"workspace": name, "title": title, "module": module, "shortcuts": len(picks)}


@frappe.whitelist()
def scan_desk_visibility() -> dict:
	"""Report which installed apps are visible / hidden / missing a desk."""
	frappe.only_for("System Manager")
	installed = set(frappe.get_installed_apps() or []) - _SKIP_APPS
	mod_app = _module_app_map()
	try:
		frappe.setup_module_map()
		module_app = getattr(frappe.local, "module_app", None) or {}
	except Exception:
		module_app = {}
	installed_modules = {
		frappe.scrub(m) for app, mods in module_app.items() if app in installed for m in mods
	}
	module_defs = set(frappe.get_all("Module Def", pluck="name", ignore_permissions=True))

	workspaces = frappe.get_all(
		"Workspace",
		fields=["name", "label", "title", "module", "is_hidden", "parent_page", "content"],
		ignore_permissions=True,
	)
	try:
		from omnexa_core.omnexa_core.sector_registry import get_sector_parent_titles

		sector_titles = set(get_sector_parent_titles())
	except Exception:
		sector_titles = set()

	visible_titles = {
		_norm_title(w.get("title") or w.get("label") or w.get("name"))
		for w in workspaces
		if not w.get("is_hidden")
	}
	manual_hidden = get_hidden_desk_apps()

	app_state: dict[str, dict] = {
		app: {"visible": [], "hidden_candidates": [], "manual_hidden": app in manual_hidden}
		for app in installed
	}

	for page in workspaces:
		module = (page.get("module") or "").strip()
		module_ok = not module or module in module_defs or frappe.scrub(module) in installed_modules
		owners = _workspace_owners(page, mod_app)
		for app in owners & installed:
			entry = app_state[app]
			if page.get("is_hidden"):
				if module_ok and not _is_stub_workspace(page, sector_titles):
					norm = _norm_title(page.get("title") or page.get("label") or page.get("name"))
					if norm not in visible_titles:
						kinds = _content_kinds(page.get("content"))
						entry["hidden_candidates"].append(
							{
								"name": page["name"],
								"title": page.get("title") or page.get("label") or page["name"],
								"module": module,
								"direct_module": mod_app.get(module) == app,
								"score": len(kinds & _CONTENT_TYPES),
								"empty": not (kinds & _CONTENT_TYPES),
							}
						)
			elif module_ok:
				entry["visible"].append(page["name"])

	# Effective visibility — same filters the desk sidebar applies
	# (manual desk_hidden_apps + company activity scope) for this user.
	eff_visible_names: set[str] = set()
	try:
		from omnexa_core.omnexa_core.app_visibility import (
			_filter_workspace_pages,
			get_desk_hidden_for_user,
		)

		eff_hidden = get_desk_hidden_for_user()
		eff_pages = _filter_workspace_pages(workspaces, eff_hidden)
		eff_visible_names = {p.get("name") for p in eff_pages}
	except Exception:
		eff_visible_names = {w["name"] for w in workspaces if not w.get("is_hidden")}

	result = {"visible": [], "scope_hidden": [], "manual_hidden": [], "hidden_candidates": [], "_pending": {}}
	for app, state in sorted(app_state.items()):
		if state["visible"]:
			if any(n in eff_visible_names for n in state["visible"]):
				result["visible"].append(app)
			else:
				reason = "manual" if state["manual_hidden"] else "activity"
				result["scope_hidden"].append({"app": app, "reason": reason})
				if state["manual_hidden"]:
					result["manual_hidden"].append(app)
			continue
		if state["manual_hidden"]:
			result["manual_hidden"].append(app)
			continue
		result["_pending"][app] = state
		if state["hidden_candidates"]:
			cands = sorted(
				state["hidden_candidates"],
				key=lambda c: (c["direct_module"], c["score"]),
				reverse=True,
			)
			result["hidden_candidates"].append({"app": app, "pick": cands[0]["name"], "empty": cands[0]["empty"]})
	return result


@frappe.whitelist()
def fix_desk_visibility() -> dict:
	"""Unhide + backfill the best desk per invisible installed app; create desks when none exist."""
	frappe.only_for("System Manager")
	report = scan_desk_visibility()
	pending = report.pop("_pending", {}) or {}
	report.pop("hidden_candidates", None)
	fixed, created, no_desk = [], [], []
	mod_app = _module_app_map()

	for app, state in sorted(pending.items()):
		candidates = state.get("hidden_candidates") or []
		if candidates:
			candidates.sort(key=lambda c: (c["direct_module"], c["score"]), reverse=True)
			pick = candidates[0]["name"]
			ws_module = candidates[0].get("module") or ""
			doc = frappe.get_doc("Workspace", pick)
			added = _ensure_desk_content(doc, ws_module or _best_module_for_app(app, mod_app) or "")
			doc.is_hidden = 0
			doc.parent_page = ""
			if not doc.for_user:
				doc.public = 1
			doc.flags.ignore_permissions = True
			with _workspace_write_flags():
				doc.save(ignore_permissions=True)
			fixed.append({"app": app, "workspace": pick, "shortcuts_added": added})
			continue
		made = _create_app_workspace(app, mod_app)
		if made:
			created.append({"app": app, **made})
		else:
			no_desk.append(app)

	frappe.db.commit()
	clear_visibility_caches()
	return {
		"fixed": fixed,
		"created": created,
		"no_desk": no_desk,
		"manual_hidden": report.get("manual_hidden", []),
		"visible_count": len(report.get("visible", [])),
	}


def clear_visibility_caches() -> None:
	try:
		from omnexa_core.omnexa_core.app_visibility import clear_desk_visibility_cache

		clear_desk_visibility_cache()
	except Exception:
		pass
	try:
		frappe.cache.hdel("omnexa_desk_hidden_by_user", frappe.session.user)
	except Exception:
		pass
