/* ERPGenex — group every workspace's KPI number-cards and chart blocks into a
   single full-width, collapsible "KPIs & Charts" section (collapsed by default).
   Pure DOM reparenting: no data or permission changes; widgets keep rendering.
   Detection uses the block attributes Frappe sets on render
   (number_card_name / chart_name), which exist in both read-only and edit mode. */
(function () {
	"use strict";

	var PANEL_ID = "egx-kpi-charts-panel";
	var STORAGE_KEY = "egx_kpi_charts_open";
	var BLOCK_SEL =
		".ce-block:has([number_card_name]), .ce-block:has([chart_name])";

	function t(ar, en) {
		return (frappe.boot && frappe.boot.lang) === "en" ? en : ar;
	}

	function isWorkspaceView() {
		// Workspace pages render EditorJS blocks inside .editor-js-container;
		// custom desk Pages use .page-content and never produce .ce-block widgets.
		return $(".layout-main-section .editor-js-container").length > 0;
	}

	// KPI/chart blocks that are not already inside the panel.
	function collectBlocks() {
		var blocks = [];
		$(BLOCK_SEL).each(function () {
			var $b = $(this);
			if ($b.closest("#" + PANEL_ID).length) return;
			blocks.push($b);
		});
		return blocks;
	}

	// ---- custom "command center" pages (e.g. accounting_workspace) ----------
	// They render .aws-cc-kpis cards plus .aws-cc-section blocks; sections that
	// contain .aws-cc-chart charts belong inside the same collapsible group.
	function awsTargets() {
		var $cc = $(".aws-cc").first();
		if (!$cc.length) return null;
		var $kpis = $cc.children(".aws-cc-kpis");
		var $chartSecs = $cc.children(".aws-cc-section").filter(function () {
			return $(this).find(".aws-cc-chart").length > 0;
		});
		return $kpis.add($chartSecs);
	}

	function syncAwsPanel() {
		var $targets = awsTargets();
		if (!$targets || !$targets.length) return false;
		var $cc = $(".aws-cc").first();
		var $panel = $cc.children("#" + PANEL_ID);
		if (!$panel.length) {
			var open = false;
			try { open = window.localStorage.getItem(STORAGE_KEY) === "1"; } catch (e) {}
			$panel = $(
				'<div id="' + PANEL_ID + '" class="egx-kpi-charts-panel' + (open ? " egx-open" : "") + '">' +
					'<button type="button" class="egx-kpi-head">' +
						'<i class="fa fa-bar-chart egx-kpi-icon"></i>' +
						'<span class="egx-kpi-title">' + frappe.utils.escape_html(t("المؤشرات والرسوم البيانية", "KPIs & Charts")) + "</span>" +
						'<span class="egx-kpi-count"></span>' +
						'<i class="fa fa-chevron-down egx-kpi-chevron"></i>' +
					"</button>" +
					'<div class="egx-kpi-body"></div>' +
				"</div>"
			);
			$panel.find(".egx-kpi-head").on("click", function () {
				var nowOpen = !$panel.hasClass("egx-open");
				$panel.toggleClass("egx-open", nowOpen);
				try { window.localStorage.setItem(STORAGE_KEY, nowOpen ? "1" : "0"); } catch (e) {}
				setTimeout(function () { $(window).trigger("resize"); }, 60);
			});
			var $head = $cc.children(".aws-cc-head").first();
			if ($head.length) $head.after($panel); else $cc.prepend($panel);
		}
		var $body = $panel.find(".egx-kpi-body");
		$targets.each(function () {
			var $el = $(this);
			if (!$el.closest("#" + PANEL_ID).length) $body.append($el);
		});
		$panel.find(".egx-kpi-count").text($body.children().length);
		return true;
	}

	function buildPanel(blocks) {
		var $container = $(".editor-js-container").first();
		if (!$container.length) return false;

		var open = false;
		try { open = window.localStorage.getItem(STORAGE_KEY) === "1"; } catch (e) {}

		var $panel = $('<div id="' + PANEL_ID + '" class="egx-kpi-charts-panel' + (open ? " egx-open" : "") + '"></div>');
		var $head = $(
			'<button type="button" class="egx-kpi-head">' +
				'<i class="fa fa-bar-chart egx-kpi-icon"></i>' +
				'<span class="egx-kpi-title">' + frappe.utils.escape_html(t("المؤشرات والرسوم البيانية", "KPIs & Charts")) + "</span>" +
				'<span class="egx-kpi-count"></span>' +
				'<i class="fa fa-chevron-down egx-kpi-chevron"></i>' +
			"</button>"
		);
		var $body = $('<div class="egx-kpi-body"></div>');

		$head.on("click", function () {
			var nowOpen = !$panel.hasClass("egx-open");
			$panel.toggleClass("egx-open", nowOpen);
			try { window.localStorage.setItem(STORAGE_KEY, nowOpen ? "1" : "0"); } catch (e) {}
			// charts keep width inside max-height:0; nudge resize for safety
			setTimeout(function () { $(window).trigger("resize"); }, 60);
		});

		$panel.append($head).append($body);
		$container.prepend($panel);
		return true;
	}

	function syncPanel() {
		var done = false;
		// mode 1 — standard Frappe workspace (EditorJS blocks)
		if (isWorkspaceView()) {
			var $panel = $("#" + PANEL_ID);
			var blocks = collectBlocks();
			if (!$panel.length) {
				if (blocks.length && buildPanel(blocks)) {
					$panel = $("#" + PANEL_ID);
				}
			}
			if ($panel.length) {
				var $body = $panel.find(".egx-kpi-body");
				blocks.forEach(function ($b) { $body.append($b); });
				$panel.find(".egx-kpi-count").text($body.children(".ce-block").length);
				done = true;
			}
		}
		// mode 2 — custom command-center pages (.aws-cc*)
		if (syncAwsPanel()) done = true;
		return done;
	}

	function pendingTargets() {
		return collectBlocks().length + (awsTargets() ? awsTargets().length : 0);
	}

	// Widgets render asynchronously after page data loads — observe until they appear.
	var observer = null;
	function watch() {
		if (observer || typeof MutationObserver === "undefined") return;
		observer = new MutationObserver(function () {
			syncPanel();
			// keep observing while ungrouped KPI/chart elements may still render
			if (!pendingTargets()) {
				observer.disconnect();
				observer = null;
			}
		});
		var target =
			document.querySelector(".editor-js-container") ||
			document.querySelector(".layout-main-section");
		if (target) {
			observer.observe(target, { childList: true, subtree: true });
		}
	}

	function schedule() {
		// several attempts cover slow widget fetches; observer covers the rest
		[300, 900, 1800, 3200].forEach(function (ms) {
			setTimeout(function () {
				if (!syncPanel()) watch();
			}, ms);
		});
	}

	// Safety net: the desk is an SPA — widgets render asynchronously on every
	// route change, the router may not be ready when this script evaluates, and
	// observers get disconnected once a page settles. A light interval keeps the
	// grouping correct across all of that.
	var routerBound = false;
	setInterval(function () {
		if (window.frappe && frappe.router && typeof frappe.router.on === "function" && !routerBound) {
			routerBound = true;
			frappe.router.on("change", schedule);
		}
		if (!$(".layout-main-section .editor-js-container, .aws-cc").length) return;
		if (!$("#" + PANEL_ID).length || pendingTargets()) {
			syncPanel();
		} else {
			watch();
		}
	}, 1500);

	if (document.readyState === "loading") {
		document.addEventListener("DOMContentLoaded", schedule);
	} else {
		schedule();
	}
	if (window.frappe && frappe.router && typeof frappe.router.on === "function") {
		routerBound = true;
		frappe.router.on("change", schedule);
	}
})();
