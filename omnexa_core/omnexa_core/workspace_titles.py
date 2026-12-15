# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Workspace → screen mapping for desk page titles (Workspace / Page).

Builds a canonical ``doctype -> workspace`` map from ``Workspace Link``
and ``Workspace Shortcut`` rows so every desk screen can show
``<Workspace> / <Page>`` in its title. The map is cached;
``clear_workspace_title_cache`` is wired to Workspace save/delete events
in hooks.
"""

from __future__ import annotations

import frappe

_CACHE_KEY = "omnexa_workspace_title_map"
_INDEX_CACHE_KEY = "omnexa_workspace_key_index"


def _workspace_rows() -> list[dict]:
	"""Public workspaces ordered so the most specific (shortest title)
	workspace wins when a DocType is linked from several workspaces."""
	workspaces = frappe.get_all(
		"Workspace",
		filters={"public": 1},
		fields=["name", "title", "module"],
	)
	workspaces.sort(key=lambda w: (len(w.title or w.name), w.name))
	return workspaces


def _links_for(workspace_names: list[str]) -> dict[str, list[tuple[str, str]]]:
	"""``{workspace_name: [(link_type, link_to), ...]}`` merged from the
	Workspace Link and Workspace Shortcut child tables."""
	out: dict[str, list[tuple[str, str]]] = {name: [] for name in workspace_names}
	if not workspace_names:
		return out

	for row in frappe.get_all(
		"Workspace Link",
		filters={"parent": ["in", workspace_names], "parenttype": "Workspace"},
		fields=["parent", "link_type", "link_to"],
	):
		if row.link_to:
			out.setdefault(row.parent, []).append((row.link_type, row.link_to))

	for row in frappe.get_all(
		"Workspace Shortcut",
		filters={"parent": ["in", workspace_names], "parenttype": "Workspace"},
		fields=["parent", "type", "link_to"],
	):
		if row.link_to and row.type in ("DocType", "Report", "Page"):
			out.setdefault(row.parent, []).append((row.type, row.link_to))

	return out


def _module_index(link_rows: dict[str, list[tuple[str, str]]]) -> dict[tuple[str, str], str]:
	"""``{(link_type, link_to): module}`` for every linked DocType / Report /
	Page so the canonical workspace can be matched by owning module."""
	by_type: dict[str, set[str]] = {}
	for rows in link_rows.values():
		for link_type, link_to in rows:
			if link_type in ("DocType", "Report", "Page"):
				by_type.setdefault(link_type, set()).add(link_to)

	modules: dict[tuple[str, str], str] = {}
	for link_type, names in by_type.items():
		if not names:
			continue
		for row in frappe.get_all(
			link_type, filters={"name": ["in", list(names)]}, fields=["name", "module"]
		):
			if row.module:
				modules[(link_type, row.name)] = row.module
	return modules


def _key_for(link_type: str, link_to: str) -> str | None:
	if link_type == "DocType":
		return link_to
	if link_type == "Report":
		return f"Report:{link_to}"
	if link_type == "Page":
		return f"Page:{link_to}"
	return None


def build_workspace_title_map() -> dict:
	"""Return ``{key: {"workspace": name, "label": title}}`` where key is
	the DocType name, ``Report:<name>`` or ``Page:<name>``.

	Resolution order per screen:
	1. Workspaces whose ``module`` matches the screen's owning module
	   (e.g. Journal Entry → the "Omnexa Accounting" workspace, never a
	   vertical workspace that merely links the shared DocType).
	2. Fallback: the first (most specific / shortest-title) workspace
	   linking the screen."""
	workspaces = _workspace_rows()
	if not workspaces:
		return {}
	ws_title = {w.name: (w.title or w.name) for w in workspaces}
	links = _links_for([w.name for w in workspaces])
	modules = _module_index(links)

	out: dict[str, dict] = {}

	def claim(ws: dict, link_type: str, link_to: str) -> None:
		key = _key_for(link_type, link_to)
		if key and key not in out:
			out[key] = {"workspace": ws["name"], "label": ws_title[ws["name"]]}

	# Pass 1 — owning-module match only.
	for ws in workspaces:
		ws_module = ws.get("module")
		if not ws_module:
			continue
		for link_type, link_to in links.get(ws.name, []):
			if modules.get((link_type, link_to)) == ws_module:
				claim(ws, link_type, link_to)

	# Pass 2 — any workspace (existing shortest-title heuristic).
	for ws in workspaces:
		for link_type, link_to in links.get(ws.name, []):
			claim(ws, link_type, link_to)

	return out


def get_workspace_title_map() -> dict:
	"""Cached map; whitelisted for the desk client."""
	cached = frappe.cache().get_value(_CACHE_KEY)
	if cached:
		return cached
	mapping = build_workspace_title_map()
	frappe.cache().set_value(_CACHE_KEY, mapping)
	return mapping


def build_workspace_key_index() -> dict:
	"""Return ``{key: [workspace_name, ...]}`` listing EVERY public workspace
	that links a DocType / Report / Page — the reverse of the canonical map.
	Used by the desk breadcrumb resolver to test whether the workspace the
	user navigated from actually contains the current screen."""
	workspaces = _workspace_rows()
	if not workspaces:
		return {}
	links = _links_for([w.name for w in workspaces])

	out: dict[str, list[str]] = {}
	for ws in workspaces:
		for link_type, link_to in links.get(ws.name, []):
			key = _key_for(link_type, link_to)
			if key:
				out.setdefault(key, [])
				if ws.name not in out[key]:
					out[key].append(ws.name)
	return out


def get_workspace_key_index() -> dict:
	cached = frappe.cache().get_value(_INDEX_CACHE_KEY)
	if cached:
		return cached
	index = build_workspace_key_index()
	frappe.cache().set_value(_INDEX_CACHE_KEY, index)
	return index


@frappe.whitelist()
def get_workspace_title_map_api() -> dict:
	return get_workspace_title_map()


@frappe.whitelist()
def get_workspace_key_index_api() -> dict:
	return get_workspace_key_index()


def clear_workspace_title_cache(doc=None, method=None) -> None:
	try:
		frappe.cache().delete_value(_CACHE_KEY)
		frappe.cache().delete_value(_INDEX_CACHE_KEY)
	except Exception:
		pass
