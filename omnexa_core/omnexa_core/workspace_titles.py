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


def _workspace_rows() -> list[dict]:
	"""Public workspaces ordered so the most specific (shortest title)
	workspace wins when a DocType is linked from several workspaces."""
	workspaces = frappe.get_all(
		"Workspace",
		filters={"public": 1},
		fields=["name", "title"],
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


def build_workspace_title_map() -> dict:
	"""Return ``{key: {"workspace": name, "label": title}}`` where key is
	the DocType name, ``Report:<name>`` or ``Page:<name>``. The first
	(most specific) workspace linking a screen wins."""
	workspaces = _workspace_rows()
	if not workspaces:
		return {}
	ws_title = {w.name: (w.title or w.name) for w in workspaces}
	links = _links_for([w.name for w in workspaces])

	out: dict[str, dict] = {}
	for ws in workspaces:
		for link_type, link_to in links.get(ws.name, []):
			if link_type == "DocType":
				key = link_to
			elif link_type == "Report":
				key = f"Report:{link_to}"
			elif link_type == "Page":
				key = f"Page:{link_to}"
			else:
				continue
			if key not in out:
				out[key] = {"workspace": ws.name, "label": ws_title[ws.name]}
	return out


def get_workspace_title_map() -> dict:
	"""Cached map; whitelisted for the desk client."""
	cached = frappe.cache().get_value(_CACHE_KEY)
	if cached:
		return cached
	mapping = build_workspace_title_map()
	frappe.cache().set_value(_CACHE_KEY, mapping)
	return mapping


@frappe.whitelist()
def get_workspace_title_map_api() -> dict:
	return get_workspace_title_map()


def clear_workspace_title_cache(doc=None, method=None) -> None:
	try:
		frappe.cache().delete_value(_CACHE_KEY)
	except Exception:
		pass
