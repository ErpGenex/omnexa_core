/* global frappe */
// Workspace-context breadcrumb resolution.
//
// Fixes the Frappe default where breadcrumbs resolve a screen's workspace
// via ``module_wise_workspaces[module][0]`` (first workspace of the module),
// which ignores the workspace the user actually navigated from.
//
// Resolution order (per ERPGenex navigation-context spec):
//   1. The workspace the user is operating in (most recent workspace route
//      in this tab — sessionStorage, so it is per-tab and survives refresh).
//      Used only when that workspace actually links the current DocType.
//   2. The canonical workspace from Workspace Link/Shortcut rows (server map).
//   3. Frappe's original module-based resolution (untouched fallback).
//
// Everything is additive: the original ``frappe.breadcrumbs.set_workspace``
// is preserved and only bypassed when a verified context exists.

(function () {
	"use strict";

	var ORIGIN_KEY = "egx.breadcrumb_origin";
	var map = null; // canonical doctype -> {workspace, label}
	var index = null; // doctype -> [workspace names] (all linkers)
	var requested = false;

	function route() {
		try {
			return frappe.get_route() || [];
		} catch (e) {
			return [];
		}
	}

	/* ── originating workspace tracking (per-tab) ─────────────── */

	function allowed_workspace_names() {
		var names = {};
		(frappe.boot.allowed_workspaces || []).forEach(function (p) {
			if (p && p.name) names[p.name] = true;
		});
		return names;
	}

	function workspace_name_from_title(title) {
		// Public workspace route gives the title; Workspace.name == title for
		// ERPGenex workspaces, but resolve via allowed_workspaces to be safe.
		var pages = frappe.boot.allowed_workspaces || [];
		for (var i = 0; i < pages.length; i++) {
			if (pages[i] && pages[i].title === title) return pages[i].name;
		}
		return title;
	}

	function save_origin(ws) {
		try {
			sessionStorage.setItem(
				ORIGIN_KEY,
				JSON.stringify({ name: ws.name, label: ws.label || ws.name, ts: Date.now() })
			);
		} catch (e) {
			/* ignore */
		}
	}

	function load_origin() {
		try {
			return JSON.parse(sessionStorage.getItem(ORIGIN_KEY) || "null");
		} catch (e) {
			return null;
		}
	}

	function workspace_route_info(r) {
		// ["Workspaces", title] or ["Workspaces", "private", title].
		if (!r || r[0] !== "Workspaces") return null;
		if (r[1] === "private") return { private: true };
		var title = r[1] || null;
		if (!title) return null;
		return { name: workspace_name_from_title(title), label: title };
	}

	function on_route_change() {
		patch(); // breadcrumbs object may arrive after this script
		var info = workspace_route_info(route());
		if (info && info.name) {
			save_origin(info);
		} else if (info && info.private) {
			// Private workspaces have no stable public breadcrumb target —
			// drop any stale public origin so canonical resolution applies.
			try {
				sessionStorage.removeItem(ORIGIN_KEY);
			} catch (e) {
				/* ignore */
			}
		}
		ensure_data();
	}

	/* ── workspace/doctype data ───────────────────────────────── */

	function ensure_data() {
		if (requested) return;
		requested = true;
		frappe.call({
			method: "omnexa_core.omnexa_core.workspace_titles.get_workspace_key_index_api",
			callback: function (r) {
				index = (r && r.message) || {};
				refresh_breadcrumbs();
			},
		});
		frappe.call({
			method: "omnexa_core.omnexa_core.workspace_titles.get_workspace_title_map_api",
			callback: function (r) {
				map = (r && r.message) || {};
				refresh_breadcrumbs();
			},
		});
	}

	function refresh_breadcrumbs() {
		// Re-render breadcrumbs once async maps arrive so the first paint of a
		// deep-linked screen does not keep the module-default workspace.
		try {
			if (frappe.breadcrumbs && frappe.breadcrumbs.update) {
				frappe.breadcrumbs.update();
			}
		} catch (e) {
			/* ignore */
		}
	}

	/* ── resolution ───────────────────────────────────────────── */

	function workspace_allowed(name, allowed) {
		return !!name && !!allowed[name];
	}

	function origin_workspace_for(doctype, allowed) {
		var origin = load_origin();
		if (!origin || !origin.name || !index) return null;
		var linkers = index[doctype];
		if (!linkers || linkers.indexOf(origin.name) === -1) return null;
		if (!workspace_allowed(origin.name, allowed)) return null;
		return { name: origin.name, label: origin.label || origin.name };
	}

	function canonical_workspace_for(doctype, allowed) {
		var entry = map && map[doctype];
		if (entry && entry.workspace && workspace_allowed(entry.workspace, allowed)) {
			return { name: entry.workspace, label: entry.label || entry.workspace };
		}
		return null;
	}

	function resolve_workspace(doctype) {
		if (!doctype) return null;
		var allowed = allowed_workspace_names();
		return (
			origin_workspace_for(doctype, allowed) || canonical_workspace_for(doctype, allowed)
		);
	}

	/* ── patch ────────────────────────────────────────────────── */

	function patch() {
		if (
			!frappe.breadcrumbs ||
			!frappe.breadcrumbs.set_workspace ||
			frappe.breadcrumbs.__egx_workspace_context
		) {
			return;
		}
		var original = frappe.breadcrumbs.set_workspace;
		frappe.breadcrumbs.set_workspace = function (breadcrumbs) {
			var ws = resolve_workspace(breadcrumbs.doctype);
			if (ws) {
				breadcrumbs.workspace = ws.name;
				breadcrumbs.egx_workspace_label = ws.label;
				return;
			}
			return original.call(this, breadcrumbs);
		};

		// Workspace name != title for some workspaces (e.g. "RE Development"
		// -> "Real Estate Development"); render the human title in the crumb.
		var original_ws_crumb = frappe.breadcrumbs.set_workspace_breadcrumb;
		frappe.breadcrumbs.set_workspace_breadcrumb = function (breadcrumbs) {
			if (!breadcrumbs.egx_workspace_label) {
				return original_ws_crumb.call(this, breadcrumbs);
			}
			if (!breadcrumbs.workspace) {
				this.set_workspace(breadcrumbs);
			}
			if (!breadcrumbs.workspace) return;
			this.append_breadcrumb_element(
				"/app/" + frappe.router.slug(breadcrumbs.workspace),
				__(breadcrumbs.egx_workspace_label)
			);
		};
		frappe.breadcrumbs.__egx_workspace_context = true;
	}

	function boot() {
		patch();
		ensure_data();
		if (frappe.router && frappe.router.on) {
			frappe.router.on("change", on_route_change);
		}
		on_route_change();
	}

	if (document.readyState === "loading") {
		document.addEventListener("DOMContentLoaded", boot);
	} else {
		boot();
	}
})();
