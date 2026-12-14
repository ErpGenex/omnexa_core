/* global frappe */
// Workspace-based page titles: every desk screen shows "<Workspace> / <Page>".
//
// Resolution order for the workspace label:
//   1. The workspace the user just navigated from (workspace -> screen click).
//   2. The canonical workspace mapped from Workspace Link rows (server).
// Direct links, awesomebar search and cross-page navigation fall back to (2).

(function () {
	"use strict";

	var ORIGIN_KEY = "egx.workspace_origin";
	var CONTENT_PREFIXES = {
		List: 1, Form: 1, Tree: 1, Kanban: 1, Calendar: 1, Gantt: 1,
		Dashboard: 1, Image: 1, Inbox: 1, Map: 1, "query-report": 1,
	};

	var map = null;
	var map_requested = false;
	var prev_route = null;
	var nav_origin_label = null; // workspace label when arriving from a workspace page
	var observer = null;
	var patch_timer = null;

	function esc(s) {
		return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
			return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
		});
	}

	function route() {
		try { return frappe.get_route() || []; } catch (e) { return []; }
	}

	/* ── workspace origin tracking ─────────────────────────────── */

	function workspace_label_from_route(r) {
		// Normalized workspace routes: ["Workspaces", title] or
		// ["Workspaces", "private", title].
		if (!r || r[0] !== "Workspaces") return null;
		if (r[1] === "private") return r[2] || null;
		return r[1] || null;
	}

	function load_origin() {
		try {
			return JSON.parse(sessionStorage.getItem(ORIGIN_KEY) || "null");
		} catch (e) { return null; }
	}

	function save_origin(label) {
		if (!label) return;
		try {
			sessionStorage.setItem(ORIGIN_KEY, JSON.stringify({ label: label, ts: Date.now() }));
		} catch (e) { /* ignore */ }
	}

	/* ── canonical doctype -> workspace map ────────────────────── */

	function request_map() {
		if (map || map_requested) return;
		map_requested = true;
		frappe.call({
			method: "omnexa_core.omnexa_core.workspace_titles.get_workspace_title_map_api",
			callback: function (r) {
				map = (r && r.message) || {};
				schedule_patch();
			},
		});
	}

	/* ── route -> screen key ───────────────────────────────────── */

	function screen_key(r) {
		if (!r || !r.length) return null;
		var head = r[0];
		if (head === "query-report" || head === "view-report") {
			return r[1] ? "Report:" + r[1] : null;
		}
		if (CONTENT_PREFIXES[head]) {
			return r[1] || null; // doctype name
		}
		return null;
	}

	function workspace_label_for(key) {
		if (!key) return null;
		if (map && map[key] && map[key].label) {
			return __(map[key].label);
		}
		return null;
	}

	function current_workspace_label() {
		var r = route();
		var key = screen_key(r);
		if (!key) return null;
		// Arriving directly from a workspace page keeps that workspace.
		if (nav_origin_label) return __(nav_origin_label);
		var canonical = workspace_label_for(key);
		if (canonical) return canonical;
		// Last resort: stored origin (e.g. page reload mid-navigation).
		var origin = load_origin();
		return origin && origin.label ? __(origin.label) : null;
	}

	/* ── DOM patching ──────────────────────────────────────────── */

	function patch_titles() {
		patch_timer = null;
		var label = current_workspace_label();
		var $titles = $(".page-head .title-text").filter(function () {
			return $(this).closest(".page-container, .layout-main-section, .main-section").is(":visible") ||
				$(this).is(":visible");
		});
		$titles.each(function () {
			var $el = $(this);
			var $old = $el.children(".egx-ws-title-prefix");
			if (!label) {
				$old.remove();
				return;
			}
			var prefix = esc(label) + " / ";
			// Single-title rule: if the page title already carries the
			// workspace label, do not stack a second prefix on top.
			var $clone = $el.clone();
			$clone.children(".egx-ws-title-prefix").remove();
			var plain = ($clone.text() || "").trim();
			if (plain === label || plain.indexOf(label + " /") === 0 || plain.indexOf(label + " -") === 0) {
				$old.remove();
				return;
			}
			if ($old.length) {
				if ($old.text() !== prefix) $old.text(prefix);
				return;
			}
			$el.prepend('<span class="egx-ws-title-prefix">' + prefix + "</span>");
		});
	}

	function schedule_patch() {
		if (patch_timer) return;
		patch_timer = setTimeout(patch_titles, 60);
	}

	function ensure_style() {
		if ($("#egx-ws-title-style").length) return;
		$("head").append(
			"<style id='egx-ws-title-style'>" +
			".egx-ws-title-prefix{opacity:.55;font-weight:500;white-space:nowrap;}" +
			"</style>"
		);
	}

	/* ── router + observer wiring ──────────────────────────────── */

	function on_route_change() {
		var r = route();
		var ws_label = workspace_label_from_route(r);
		if (ws_label) {
			save_origin(ws_label);
			nav_origin_label = ws_label;
		} else if (prev_route && prev_route[0] === "Workspaces") {
			// Navigated workspace -> screen: keep that workspace for this page.
			var origin = load_origin();
			nav_origin_label = (origin && origin.label) || null;
		} else {
			nav_origin_label = null; // page->page: canonical workspace applies
		}
		prev_route = r;
		if (screen_key(r)) request_map();
		schedule_patch();
	}

	function boot() {
		ensure_style();
		request_map();
		if (frappe.router && frappe.router.on) {
			frappe.router.on("change", on_route_change);
		}
		// Titles are set asynchronously after route change — watch the DOM.
		observer = new MutationObserver(function () { schedule_patch(); });
		observer.observe(document.body, {
			childList: true,
			subtree: true,
		});
		on_route_change();
	}

	if (document.readyState === "loading") {
		document.addEventListener("DOMContentLoaded", boot);
	} else {
		boot();
	}
})();
