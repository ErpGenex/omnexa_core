/**
 * ERPGenEx Report Organizational Context
 *
 * The global header (Company / Branch / Activity) is the ONLY place where the
 * organizational scope may be changed.  On every Query/Script Report page this
 * module:
 *   1. hides the duplicated Company / Branch / Activity filter controls, and
 *   2. renders a compact read-only context bar with the active scope.
 *
 * Enforcement of the same scope on the backend lives in
 * omnexa_core.omnexa_core.report_context (whitelisted run/export_query
 * wrappers), so tampering with the UI or the request cannot widen access.
 */
(function () {
	"use strict";

	var ORG_FIELDS = { company: 1, branch: 1, activity: 1 };
	var FILTER_ROOTS = ".page-form, .filter-section, .standard-filter-section, .report-filter, .filter-area";
	var applied_attr = "data-egx-orgctx";
	var observer = null;
	var timer = null;

	function is_report_route() {
		// frappe.route is unreliable on this desk build — use the URL path.
		var p = location.pathname || "";
		return p.indexOf("/query-report/") !== -1 || p.indexOf("/view-report/") !== -1;
	}

	function page_container() {
		return document.querySelector("#body .page-container, .main-section .page-container, .page-container");
	}

	function esc(s) {
		return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
			return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
		});
	}

	function context() {
		return (window.frappe && frappe.boot && frappe.boot.omnexa_view_context) || {};
	}

	/* ── 1. Hide duplicated organizational filter controls ────────── */
	function hide_org_filters(page) {
		var roots = page.querySelectorAll(FILTER_ROOTS);
		roots.forEach(function (root) {
			root.querySelectorAll("[data-fieldname]").forEach(function (el) {
				var fn = (el.getAttribute("data-fieldname") || "").toLowerCase();
				if (!ORG_FIELDS[fn]) return;
				var ctl = el.closest(".frappe-control") || el.closest(".filter-field") || el;
				if (ctl && ctl.style.display !== "none") {
					ctl.style.display = "none";
					ctl.setAttribute(applied_attr, "1");
				}
			});
		});
	}

	/* ── 2. Read-only context bar ─────────────────────────────────── */
	function chip(icon, label, value) {
		return (
			'<span class="egx-ctx-chip">' +
			'<i class="fa ' + icon + '"></i>' +
			'<span class="egx-ctx-label">' + esc(__(label)) + ':</span>' +
			'<span class="egx-ctx-value">' + esc(value) + "</span>" +
			"</span>"
		);
	}

	function build_context_bar() {
		var ctx = context();
		var company = ctx.company || "";
		var branch = ctx.view_all_branches
			? __("All Branches")
			: (ctx.branch_label || ctx.branch || "");
		var activity = ctx.selected_activity
			? (ctx.selected_activity_label || ctx.selected_activity)
			: __("All Authorized Activities");

		var bar = document.createElement("div");
		bar.className = "unified-org-context";
		bar.setAttribute("dir", "auto");
		bar.innerHTML =
			'<span class="egx-ctx-title"><i class="fa fa-sitemap"></i> ' + esc(__("Organizational Context")) + "</span>" +
			chip("fa-building", "Company", company || __("All Companies")) +
			chip("fa-code-fork", "Branch", branch || "—") +
			chip("fa-bolt", "Activity", activity || "—");
		return bar;
	}

	function context_signature() {
		var ctx = context();
		return [
			ctx.company || "",
			ctx.view_all_branches ? "*" : (ctx.branch || ""),
			ctx.selected_activity || "",
		].join("|");
	}

	function ensure_context_bar(page) {
		var sig = context_signature();
		var existing = page.querySelector(".unified-org-context");
		if (existing) {
			// Rebuild only when the scope actually changed (avoids observer loops).
			if (existing.getAttribute("data-egx-sig") !== sig) {
				var fresh = build_context_bar();
				fresh.setAttribute("data-egx-sig", sig);
				existing.replaceWith(fresh);
			}
			return;
		}
		var anchor =
			page.querySelector(".unified-breadcrumbs") ||
			page.querySelector(".page-head") ||
			page.firstElementChild;
		if (!anchor) return;
		var bar = build_context_bar();
		bar.setAttribute("data-egx-sig", sig);
		anchor.parentNode.insertBefore(bar, anchor.nextSibling);
	}

	/* ── DataTable row height ──────────────────────────────────────
	 * Frappe query reports hardcode cellHeight:33, which vertically
	 * clips cell content (status badges, wrapped labels, currency).
	 * The datatable derives every row offset from options.cellHeight,
	 * so raising it keeps header/filter/body/total rows consistent.
	 * Only applied on report routes — other desk screens untouched. */
	var REPORT_CELL_HEIGHT = 48;

	function is_report_path() {
		return /\/(query-report|view-report)\//.test(location.pathname || "");
	}

	function wrap_data_table(DataTable) {
		if (typeof DataTable !== "function" || DataTable.__egx_wrapped) {
			return DataTable;
		}
		function ERPGenexDataTable(el, options) {
			options = options || {};
			if (
				is_report_path() &&
				(options.cellHeight == null || Number(options.cellHeight) < REPORT_CELL_HEIGHT)
			) {
				options = Object.assign({}, options, { cellHeight: REPORT_CELL_HEIGHT });
			}
			return new DataTable(el, options);
		}
		ERPGenexDataTable.__egx_wrapped = true;
		ERPGenexDataTable.prototype = DataTable.prototype;
		return ERPGenexDataTable;
	}

	(function install_data_table_wrap() {
		var current = window.DataTable;
		try {
			var stored = current;
			Object.defineProperty(window, "DataTable", {
				configurable: true,
				enumerable: true,
				get: function () {
					return stored;
				},
				set: function (v) {
					stored = wrap_data_table(v);
				},
			});
			window.DataTable = wrap_data_table(current);
		} catch (e) {
			if (window.DataTable) {
				window.DataTable = wrap_data_table(window.DataTable);
			}
		}
	})();

	/* ── orchestrator ────────────────────────────────────────────── */
	function apply() {
		if (!is_report_route()) return;
		var page = page_container();
		if (!page) return;
		hide_org_filters(page);
		ensure_context_bar(page);
	}

	function schedule() {
		clearTimeout(timer);
		timer = setTimeout(apply, 300);
	}

	function ensure_observer() {
		if (observer) return;
		observer = new MutationObserver(function (muts) {
			for (var i = 0; i < muts.length; i++) {
				if (muts[i].addedNodes && muts[i].addedNodes.length) {
					schedule();
					return;
				}
			}
		});
		observer.observe(document.body, { childList: true, subtree: true });
	}

	$(document).on("app_ready", function () {
		ensure_observer();
		apply();
	});
	if (window.frappe && frappe.router && frappe.router.on) {
		frappe.router.on("change", schedule);
	}
})();
