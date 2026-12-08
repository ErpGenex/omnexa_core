/**
 * ERPGenEx Unified Report Layout
 * Applies the approved unified report design (Project Cost Ledger reference)
 * to native Frappe Query/Script Report pages:
 *   breadcrumbs → page header → collapsible stats panel → filter panel →
 *   table toolbar (columns / export / print) → data table → pagination
 * Re-applies automatically when the SPA navigates or the report re-renders.
 */

frappe.provide("omnexa_core.unified_report");

(function () {
	"use strict";

	var applied_attr = "data-unified-applied";
	var observer = null;
	var debounce_timer = null;

	function is_report_route() {
		if (!frappe.route || !frappe.route.length) return false;
		var r = frappe.route.join("/");
		return r.indexOf("query-report") !== -1 || r.indexOf("view-report") !== -1;
	}

	function page_container() {
		return document.querySelector("#body .page-container, .main-section .page-container, .page-container");
	}

	function qs(sel, root) { return (root || document).querySelector(sel); }
	function qsa(sel, root) {
		return Array.prototype.slice.call((root || document).querySelectorAll(sel));
	}
	function esc(s) {
		return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
			return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
		});
	}

	function report_title(page) {
		var el = qs(".page-head .title-text, .page-head .title-area h1, .page-head h1", page);
		return el ? el.textContent.trim() : "";
	}

	/* ── 1. Breadcrumbs ─────────────────────────────────────────── */
	function inject_breadcrumbs(page) {
		if (qs(".unified-breadcrumbs", page)) return;
		var nav = document.createElement("nav");
		nav.className = "unified-breadcrumbs";
		nav.innerHTML =
			'<a href="/app">' + esc(__("Home")) + '</a>' +
			'<span class="separator">/</span>' +
			'<a href="/app/query-report">' + esc(__("Reports")) + '</a>' +
			'<span class="separator">/</span>' +
			'<span class="current"></span>';
		nav.querySelector(".current").textContent = report_title(page) || __("Report");
		page.insertBefore(nav, page.firstChild);
	}

	/* ── 2. Page header (icon + title block classes for the CSS) ── */
	function enhance_page_header(page) {
		var head = qs(".page-head", page);
		if (!head) return;
		head.classList.add("unified-page-header");
		var title_area = qs(".page-head .title-area, .page-head .title-text", head);
		if (title_area && !title_area.classList.contains("title-block")) {
			title_area.classList.add("title-block");
		}
		var icon = qs(".unified-page-header .icon", head);
		if (!icon) {
			var ic = document.createElement("span");
			ic.className = "icon";
			ic.innerHTML = '<i class="fa fa-file-text-o"></i>';
			(head.querySelector(".title-area") || head).insertBefore(ic, (head.querySelector(".title-area") || head).firstChild);
		}
	}

	/* ── 3. Collapsible statistics panel ────────────────────────── */
	function compute_stats() {
		var table = qs("table.data-table");
		var stats = { rows: 0, statuses: {} };
		if (!table) return stats;
		var head_cells = qsa("thead th", table);
		var status_idx = -1;
		head_cells.forEach(function (th, i) {
			if (/status|state|stage|priority/i.test(th.textContent)) status_idx = i;
		});
		qsa("tbody tr", table).forEach(function (tr) {
			var tds = qsa("td", tr);
			if (!tds.length) return;
			stats.rows += 1;
			if (status_idx >= 0 && tds[status_idx]) {
				var v = tds[status_idx].textContent.trim();
				if (v) stats.statuses[v] = (stats.statuses[v] || 0) + 1;
			}
		});
		return stats;
	}

	function kpi_card(label, value, trend) {
		return '<div class="unified-kpi-card">' +
			'<div class="kpi-label">' + esc(label) + '</div>' +
			'<div class="kpi-value">' + esc(value) + '</div>' +
			(trend ? '<div class="kpi-trend">' + esc(trend) + '</div>' : '') +
			'</div>';
	}

	function build_stats_panel(page) {
		var anchor = qs(".page-form, .filter-section, .standard-filter-section", page) || qs(".page-head", page);
		if (!anchor) return;
		var existing = qs(".unified-stats-panel", page);
		var stats = compute_stats();
		var cards = kpi_card(__("Rows"), stats.rows);
		Object.keys(stats.statuses).slice(0, 4).forEach(function (k) {
			cards += kpi_card(k, stats.statuses[k]);
		});
		if (!existing) {
			var panel = document.createElement("div");
			panel.className = "unified-stats-panel";
			panel.innerHTML =
				'<div class="stats-header">' +
				'<div class="stats-header-left">' +
				'<span class="stats-icon fa fa-chevron-right"></span>' +
				'<span class="stats-title">' + esc(__("Statistics")) + '</span>' +
				'<span class="stats-description">' + esc(__("Auto-computed from the current result set")) + '</span>' +
				'</div>' +
				'<div class="stats-toggle"><i class="fa fa-chevron-down"></i></div>' +
				'</div>' +
				'<div class="stats-content"><div class="unified-kpi-grid"></div></div>';
			anchor.parentNode.insertBefore(panel, anchor.nextSibling);
			existing = panel;
			var toggle = qs(".stats-header", panel);
			toggle.addEventListener("click", function () {
				var content = qs(".stats-content", panel);
				var icon = qs(".stats-icon", panel);
				if (content.style.display === "none") {
					content.style.display = "";
					icon.classList.remove("fa-chevron-right");
					icon.classList.add("fa-chevron-down");
				} else {
					content.style.display = "none";
					icon.classList.remove("fa-chevron-down");
					icon.classList.add("fa-chevron-right");
				}
			});
			qs(".stats-content", panel).style.display = "none";
		}
		qs(".unified-kpi-grid", existing).innerHTML = cards;
	}

	/* ── 3b. Move chart + summary widgets inside collapsible stats ── */
	function relocate_report_widgets(page) {
		var panel = qs(".unified-stats-panel", page);
		var content = panel && qs(".stats-content", panel);
		if (!content) return;
		var grid = qs(".unified-kpi-grid", content);
		[".chart-wrapper", ".report-summary"].forEach(function (sel) {
			qsa(sel, page).forEach(function (w) {
				if (w.closest(".unified-stats-panel")) return;
				content.insertBefore(w, grid || content.firstChild);
			});
		});
	}

	/* ── 4. Table toolbar: columns / export / print ──────────────── */
	function table_wrapper(table) {
		var wrap = table.closest(".datatable, .dt, .report-widget, .table-responsive");
		return wrap || table.parentNode;
	}

	function csv_escape(v) {
		v = String(v == null ? "" : v);
		return /[",\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v;
	}

	function export_csv(table) {
		var head = qsa("thead th", table).map(function (th) { return th.textContent.trim(); });
		var lines = [head.map(csv_escape).join(",")];
		qsa("tbody tr", table).forEach(function (tr) {
			var cells = qsa("td", tr).map(function (td) { return csv_escape(td.textContent.trim()); });
			if (cells.length) lines.push(cells.join(","));
		});
		var blob = new Blob(["\ufeff" + lines.join("\n")], { type: "text/csv;charset=utf-8" });
		var a = document.createElement("a");
		var title = report_title(page_container()) || "report";
		a.href = URL.createObjectURL(blob);
		a.download = title.replace(/[^\w\-]+/g, "_") + ".csv";
		a.click();
		URL.revokeObjectURL(a.href);
	}

	function build_column_menu(table, menu) {
		var head = qsa("thead th", table);
		menu.innerHTML = head.map(function (th, i) {
			var label = th.textContent.trim() || ("#" + (i + 1));
			return '<label class="unified-col-item"><input type="checkbox" data-col="' + i + '" checked> ' + esc(label) + "</label>";
		}).join("");
		qsa("input[data-col]", menu).forEach(function (cb) {
			cb.addEventListener("change", function () {
				var idx = parseInt(cb.getAttribute("data-col"), 10);
				var show = cb.checked;
				qsa("thead tr", table).forEach(function (tr) {
					var ths = qsa("th", tr);
					if (ths[idx]) ths[idx].style.display = show ? "" : "none";
				});
				qsa("tbody tr", table).forEach(function (tr) {
					var tds = qsa("td", tr);
					if (tds[idx]) tds[idx].style.display = show ? "" : "none";
				});
			});
		});
	}

	function build_toolbar(table) {
		var wrap = table_wrapper(table);
		if (!wrap || wrap.parentNode.querySelector(":scope > .unified-table-toolbar")) return;
		var bar = document.createElement("div");
		bar.className = "unified-table-toolbar";
		bar.innerHTML =
			'<div class="toolbar-left"><span class="toolbar-count"></span></div>' +
			'<div class="toolbar-right">' +
			'<div class="unified-col-wrap" style="position:relative">' +
			'<button type="button" class="btn-tool"><i class="fa fa-columns"></i> ' + esc(__("Columns")) + "</button>" +
			'<div class="unified-col-menu" style="display:none;position:absolute;right:0;top:100%;background:#fff;border:1px solid #e2e8f0;border-radius:6px;padding:8px;z-index:50;max-height:300px;overflow:auto;min-width:180px"></div>' +
			"</div>" +
			'<button type="button" class="btn-tool unified-export-csv"><i class="fa fa-download"></i> ' + esc(__("Export CSV")) + "</button>" +
			'<button type="button" class="btn-tool unified-print"><i class="fa fa-print"></i> ' + esc(__("Print")) + "</button>" +
			"</div>";
		wrap.parentNode.insertBefore(bar, wrap);

		var count = qs(".toolbar-count", bar);
		function update_count() {
			if (count) count.textContent = qsa("tbody tr", table).length + " " + __("rows");
		}
		update_count();

		var btn = qs(".btn-tool", bar);
		var menu = qs(".unified-col-menu", bar);
		btn.addEventListener("click", function (e) {
			e.stopPropagation();
			var open = menu.style.display !== "none";
			menu.style.display = open ? "none" : "";
			if (!open) build_column_menu(table, menu);
		});
		document.addEventListener("click", function (e) {
			if (!bar.contains(e.target)) menu.style.display = "none";
		});
		qs(".unified-export-csv", bar).addEventListener("click", function () { export_csv(table); });
		qs(".unified-print", bar).addEventListener("click", function () { window.print(); });
	}

	/* ── 5. Status badges ───────────────────────────────────────── */
	var STATUS_MAP = {
		"active": "active", "submitted": "submitted", "draft": "draft",
		"planning": "planning", "on hold": "on_hold", "overdue": "overdue",
		"cancelled": "cancelled", "canceled": "cancelled", "completed": "active",
		"closed": "submitted", "open": "planning", "pending": "draft"
	};

	function enhance_status_cells(table) {
		var head = qsa("thead th", table);
		var idxs = [];
		head.forEach(function (th, i) {
			if (/status|state|stage|priority/i.test(th.textContent)) idxs.push(i);
		});
		if (!idxs.length) return;
		qsa("tbody tr", table).forEach(function (tr) {
			var tds = qsa("td", tr);
			idxs.forEach(function (i) {
				var td = tds[i];
				if (!td || td.querySelector(".unified-status-badge")) return;
				var v = td.textContent.trim();
				if (!v) return;
				var key = v.toLowerCase();
				var cls = STATUS_MAP[key] || "";
				td.innerHTML = '<span class="unified-status-badge ' + cls + '">' + esc(v) + "</span>";
			});
		});
	}

	/* ── orchestrator ───────────────────────────────────────────── */
	var exempt_cache = {};
	var exempt_pending = {};

	function report_name_from_route() {
		if (!frappe.route || !frappe.route.length) return "";
		var r = frappe.route.join("/");
		var m = r.match(/(?:query-report|view-report)\/([^/]+)/);
		return m ? decodeURIComponent(m[1]) : "";
	}

	function is_exempt_module(module, ref_doctype) {
		var hay = ((module || "") + " " + (ref_doctype || "")).toLowerCase();
		return /health|patient|clinic|education|student|nursery|school|course/.test(hay);
	}

	function check_exemption(name, done) {
		if (!name) return done(false);
		if (name in exempt_cache) return done(exempt_cache[name]);
		if (exempt_pending[name]) { exempt_pending[name].push(done); return; }
		exempt_pending[name] = [done];
		frappe.db.get_value("Report", name, ["module", "report_type", "ref_doctype"])
			.then(function (r) {
				var row = r && r.message;
				var ex = !!(row && is_exempt_module(row.module, row.ref_doctype));
				exempt_cache[name] = ex;
				(exempt_pending[name] || []).forEach(function (f) { f(ex); });
				delete exempt_pending[name];
				if (ex) apply();
			})
			.catch(function () {
				exempt_cache[name] = false;
				(exempt_pending[name] || []).forEach(function (f) { f(false); });
				delete exempt_pending[name];
			});
	}

	function apply() {
		if (!is_report_route()) {
			document.body.classList.remove("unified-report-active");
			document.body.classList.remove("egx-report-exempt");
			return;
		}
		var page = page_container();
		if (!page) return;
		var report_name = report_name_from_route();
		check_exemption(report_name, function (exempt) {
			if (exempt) {
				document.body.classList.remove("unified-report-active");
				document.body.classList.add("egx-report-exempt");
				return;
			}
			document.body.classList.remove("egx-report-exempt");
			document.body.classList.add("unified-report-active");
			inject_breadcrumbs(page);
			enhance_page_header(page);
			build_stats_panel(page);
			relocate_report_widgets(page);
			var table = qs("table.data-table", page) || qs(".datatable table", page);
			if (table) {
				build_toolbar(table);
				enhance_status_cells(table);
			}
		});
	}

	function schedule_apply() {
		clearTimeout(debounce_timer);
		debounce_timer = setTimeout(apply, 350);
	}

	function ensure_observer() {
		if (observer) return;
		observer = new MutationObserver(function (muts) {
			for (var i = 0; i < muts.length; i++) {
				if (muts[i].addedNodes && muts[i].addedNodes.length) {
					schedule_apply();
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
		frappe.router.on("change", schedule_apply);
	}

	/* legacy namespace kept for compatibility */
	omnexa_core.unified_report = {
		StatisticsPanel: { init: function () { /* handled by apply() */ } },
		OrganizationalContext: { apply_to_filters: function () {} },
		ColumnManager: { init: function () {} },
		ExportActions: { setup: function () {} },
		apply: apply
	};
})();
