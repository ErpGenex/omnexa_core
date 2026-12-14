/**
 * ERPGenEx Compact Workspace Header & Unified Statistics
 *
 * For desk/workspace pages (codex-editor pages, module hubs):
 *   1. All KPI number widgets and chart/dashboard widgets moved into a
 *      single "Statistics" accordion, collapsed by default.
 *   2. Context-aware back button on internal pages only — never on a
 *      workspace homepage (the homepage is the workspace root).
 *
 * Company / Branch / Activity are displayed ONLY in the global navbar
 * context switcher (desk_context_switcher.js). This module intentionally
 * does not render organizational context chips in page headers.
 *
 * Report pages are handled by report_org_context.js / unified_report_layout.js.
 */
(function () {
	"use strict";

	var applied_attr = "data-egx-wshdr";
	var observer = null;
	var timer = null;

	function is_report_route() {
		var p = location.pathname || "";
		return p.indexOf("/query-report/") !== -1 || p.indexOf("/view-report/") !== -1;
	}

	/* ── workspace/desk page detection ──────────────────────────── */
	function page_container() {
		return document.querySelector("#body .page-container, .main-section .page-container, .page-container");
	}

	function is_desk_page(page) {
		if (!page || is_report_route()) return false;
		// codex-editor desk pages, classic workspaces, custom desk hubs —
		// NOT plain form/list views which have their own org fields
		return !!(
			page.querySelector(".codex-editor") ||
			page.querySelector(".desk-page") ||
			page.querySelector(".widget")
		);
	}

	function has_page_head(page) {
		return !!(page && page.querySelector(".page-head"));
	}

	/* ── 1. Home / workspace homepage detection ──────────────────── */
	// Home surfaces are navigation roots — they never show a back action:
	//   - workspace homepages:      ["Workspaces", title]
	//   - desk home / private:      ["private"] or empty route
	//   - top-level single-segment custom pages (module hubs, POS, ...)
	// Everything deeper (List/Form/Report sub-screens) keeps its back button.
	function is_home_route() {
		try {
			var r = frappe.get_route() || [];
			if (!r.length) return true;
			if (r[0] === "Workspaces") return true;
			if (r[0] === "private" || r[0] === "modules") return true;
			return r.length <= 1;
		} catch (e) {
			return false;
		}
	}

	/* ── 2. Context-aware back navigation ───────────────────────── */
	function origin_workspace_route() {
		// Last workspace the user came from (stored by workspace_page_titles.js)
		var origin = null;
		try {
			origin = JSON.parse(sessionStorage.getItem("egx.workspace_origin") || "null");
		} catch (e) { /* ignore */ }
		var label = origin && origin.label;
		if (!label || !frappe.workspaces) return null;
		for (var slug in frappe.workspaces) {
			var w = frappe.workspaces[slug];
			if (w && (w.title === label || w.name === label)) {
				return ["Workspaces", w.title || w.name];
			}
		}
		return null;
	}

	function back_fallback() {
		var ws = origin_workspace_route();
		if (ws) {
			frappe.set_route(ws[0], ws[1]);
		} else {
			frappe.set_route("private");
		}
	}

	function ensure_back_button(page) {
		var head = page.querySelector(".page-head");
		if (!head) return;
		var existing = head.querySelector(".egx-back-btn");
		if (is_home_route()) {
			// Home/root pages have no parent — never show a back action.
			if (existing) existing.remove();
			return;
		}
		if (existing) return;
		var btn = document.createElement("button");
		btn.type = "button";
		btn.className = "btn-reset egx-back-btn";
		btn.title = __("Back");
		btn.setAttribute("aria-label", __("Back"));
		btn.innerHTML = '<i class="fa fa-arrow-left"></i>';
		btn.addEventListener("click", function () {
			if (window.history.length > 1) {
				window.history.back();
			} else {
				back_fallback();
			}
		});
		var row = head.querySelector(".page-head-content") || head.querySelector(".container") || head;
		var titleCol = row.querySelector(".page-title");
		if (titleCol) {
			// place inside the title column, before the title text block
			var titleArea = titleCol.querySelector(".title-area") || titleCol.firstElementChild;
			if (titleArea && titleArea.parentNode === titleCol) {
				titleCol.insertBefore(btn, titleArea);
			} else {
				titleCol.insertBefore(btn, titleCol.firstChild);
			}
		} else {
			row.insertBefore(btn, row.firstChild);
		}
	}

	/* ── 3. Statistics accordion ────────────────────────────────── */
	var STAT_WIDGET_SEL =
		".number-widget-box, .dashboard-widget-box, .number-card-widget, .chart-widget-box, .kpi-widget-box";

	function is_stat_block(block) {
		return !!block.querySelector(STAT_WIDGET_SEL);
	}

	function is_inert_block(block) {
		// empty spacer or plain section label — no interactive widgets
		if (block.querySelector(".widget, .shortcut-widget-box, a.btn, button")) return false;
		var text = (block.innerText || "").trim();
		return text.length <= 80;
	}

	function collect_stat_runs(redactor) {
		var blocks = Array.prototype.slice.call(redactor.children);
		var runs = [];
		var i = 0;
		while (i < blocks.length) {
			if (!is_stat_block(blocks[i])) {
				i++;
				continue;
			}
			// start of a run — walk back over inert blocks (section labels/spacers)
			var start = i;
			while (start > 0 && is_inert_block(blocks[start - 1])) start--;
			// extend forward over stat + inert blocks
			var end = i;
			var lastStat = i;
			while (end + 1 < blocks.length) {
				var nxt = blocks[end + 1];
				if (is_stat_block(nxt)) {
					end++;
					lastStat = end;
				} else if (is_inert_block(nxt)) {
					end++;
				} else {
					break;
				}
			}
			end = lastStat; // trailing inert blocks stay outside
			runs.push(blocks.slice(start, end + 1));
			i = end + 1;
		}
		return runs;
	}

	function find_redactor(page) {
		var redactor = page.querySelector(".codex-editor__redactor");
		if (redactor) return redactor;
		// Fallback: some custom desk pages render blocks without the
		// codex redactor wrapper. Climb from the first .ce-block to the
		// nearest ancestor that directly parents multiple blocks — never
		// nest the accordion inside a single (possibly half-width) column.
		var blocks = page.querySelectorAll(".ce-block");
		if (!blocks.length) return null;
		var parent = blocks[0].parentElement;
		while (parent && parent !== document.body) {
			if (parent.querySelectorAll(":scope > .ce-block").length > 1) return parent;
			parent = parent.parentElement;
		}
		return blocks[0].parentElement;
	}

	function build_statistics() {
		var acc = document.createElement("div");
		acc.className = "egx-statistics";
		acc.innerHTML =
			'<div class="egx-statistics-head" role="button" tabindex="0" aria-expanded="false">' +
			'<i class="fa fa-bar-chart"></i> ' +
			'<span class="egx-statistics-title">' + esc(__("Statistics")) + "</span>" +
			'<span class="egx-statistics-hint">' + esc(__("Click to view KPIs and Charts")) + "</span>" +
			'<i class="fa fa-chevron-down egx-statistics-chevron"></i>' +
			"</div>" +
			'<div class="egx-statistics-body" style="display:none"></div>';
		return acc;
	}

	function ensure_statistics(page) {
		var redactor = find_redactor(page);
		if (!redactor) return;
		// already applied?
		if (redactor.querySelector(":scope > .egx-statistics")) return;
		// idempotence per page-container
		if (page.querySelector(".egx-statistics")) return;

		var runs = collect_stat_runs(redactor);
		if (!runs.length) return;

		var acc = build_statistics();
		var body = acc.querySelector(".egx-statistics-body");

		// place the accordion where the first stat block used to be
		var anchor = runs[0][0];
		redactor.insertBefore(acc, anchor);

		runs.forEach(function (run) {
			run.forEach(function (block) {
				body.appendChild(block);
			});
		});

		var head = acc.querySelector(".egx-statistics-head");
		var toggle = function () {
			var open = body.style.display !== "none";
			body.style.display = open ? "none" : "";
			head.setAttribute("aria-expanded", String(!open));
			head.classList.toggle("open", !open);
		};
		head.addEventListener("click", toggle);
		head.addEventListener("keydown", function (e) {
			if (e.key === "Enter" || e.key === " ") {
				e.preventDefault();
				toggle();
			}
		});
	}

	/* ── orchestrator ───────────────────────────────────────────── */
	function apply() {
		var page = page_container();
		if (!page) return;
		// Back button on every desk screen EXCEPT workspace homepages.
		if (has_page_head(page)) {
			ensure_back_button(page);
		}
		// Org context lives only in the global navbar — strip any stale
		// context chips rendered by older versions of this module.
		page.querySelectorAll(".egx-ws-context").forEach(function (n) { n.remove(); });
		if (!is_desk_page(page)) {
			document.body.classList.remove("egx-desk-page");
			return;
		}
		document.body.classList.add("egx-desk-page");
		ensure_statistics(page);
	}

	function schedule() {
		clearTimeout(timer);
		timer = setTimeout(apply, 400);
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
