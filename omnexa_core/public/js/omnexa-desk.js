/**
 * Omnexa Desk Engine — unified dashboard & portal renderer.
 *
 * One engine for every app: consumes the shared context schema
 * (grouped_portals / dashboard / menu_sections / quick_links) returned by
 * per-app whitelisted endpoints and renders the warm-professional design.
 *
 * Usage:
 *   OmnexaDesk.mount(wrapper, { app, pageTitle, context: {...} | {method,args} })
 *   OmnexaDesk.renderWorkcenter($mount, ctx, opts)
 *   OmnexaDesk.renderRolePortal($mount, ctx, opts)
 */
/* global frappe */
(function () {
	"use strict";

	frappe.provide("omnexa_desk");

	const KPI_COLORS = ["#166e63", "#b45309", "#3d6b8e", "#3f7d4e", "#8a5a9e", "#a5443a"];

	function t(ar, en) {
		return (frappe.boot.lang || "").startsWith("ar") ? (ar ?? en) : (en ?? ar);
	}

	function esc(v) {
		return frappe.utils.escape_html(String(v ?? ""));
	}

	function isRtl() {
		return (frappe.boot.lang || "").startsWith("ar");
	}

	function userRoles() {
		try {
			return new Set(frappe.user_roles || []);
		} catch (e) {
			return new Set();
		}
	}

	function isAdmin(ctx) {
		return !!(ctx && ctx.is_admin) || frappe.session.user === "Administrator" || userRoles().has("System Manager");
	}

	function portalAllowed(portal, admin) {
		if (admin) return true;
		const roles = portal && portal.roles;
		if (!roles || !roles.length) return true;
		const mine = userRoles();
		return roles.some((r) => mine.has(r));
	}

	function filterGroups(groups, admin) {
		return (groups || [])
			.map((g) => ({
				...g,
				portals: (g.portals || []).filter((p) => portalAllowed(p, admin)),
			}))
			.filter((g) => g.portals.length);
	}

	function renderIcon(item, cssClass) {
		cssClass = cssClass || "oxd-nav-icon";
		const svg = item && item.icon_svg;
		const color = (item && item.icon_color) || "#166e63";
		if (svg && frappe.utils && frappe.utils.icon) {
			return `<span class="${cssClass}" style="color:${esc(color)}">${frappe.utils.icon(svg, "md")}</span>`;
		}
		return `<span class="${cssClass}">${(item && item.icon) || "▫️"}</span>`;
	}

	function navigateRoute(route) {
		if (!route) return;
		if (/^\/app\//.test(route) || route.startsWith("/legal") || route.startsWith("/education/")) {
			window.location.href = route;
			return;
		}
		frappe.set_route(route);
	}

	function bindNav($root) {
		$root.find("a[data-oxd-route]").on("click", function (e) {
			e.preventDefault();
			navigateRoute($(this).attr("data-oxd-route"));
		});
	}

	/* ---------------- pieces ---------------- */

	function renderSidebar(groups, currentRoute, ctx, opts) {
		const admin = isAdmin(ctx);
		const $aside = $('<aside class="oxd-aside"></aside>');
		const brandName = t(ctx.brand_name_ar, ctx.brand_name_en) || opts.title || t("لوحة التحكم", "Dashboard");
		$aside.append(`
			<div class="oxd-brand">
				${ctx.logo_url
					? `<img src="${esc(ctx.logo_url)}" alt="" />`
					: `<span class="oxd-brand-icon">${opts.icon || ctx.icon || "🎯"}</span>`}
				<span><strong>${esc(brandName)}</strong><small>${esc(opts.subtitle || "")}</small></span>
			</div>`);

		(groups || []).forEach((g) => {
			const portals = (g.portals || []).filter((p) => portalAllowed(p, admin) && p.exists !== false && p.route);
			if (!portals.length) return;
			$aside.append(`<div class="oxd-nav-section">${esc(t(g.label_ar, g.label_en))}</div>`);
			portals.forEach((p) => {
				const label = t(p.label_ar, p.label_en);
				const active = p.route === currentRoute ? " active" : "";
				$aside.append(`
					<a class="oxd-nav-link${active}" href="${esc(p.route)}" data-oxd-route="${esc(p.route)}">
						${renderIcon(p, "oxd-nav-icon")}
						<span>${esc(label)}</span>
					</a>`);
			});
		});
		if (opts.backRoute) {
			$aside.append(`
				<a class="oxd-nav-link oxd-nav-back" href="${esc(opts.backRoute)}" data-oxd-route="${esc(opts.backRoute)}">
					← ${esc(t("مركز العمل", "Workcenter"))}
				</a>`);
		}
		return $aside;
	}

	function renderKpis(kpis) {
		if (!kpis || !kpis.length) return $("<div></div>");
		const $grid = $('<div class="oxd-kpi-grid"></div>');
		kpis.forEach((kpi, i) => {
			const title = t(kpi.title_ar || kpi.label_ar, kpi.title_en || kpi.label_en || kpi.title);
			const color = KPI_COLORS[i % KPI_COLORS.length];
			$grid.append(`
				<div class="oxd-kpi" style="--kpi-color:${color};--kpi-soft:${color}1f">
					<div class="oxd-kpi-head"><span class="oxd-kpi-icon">${kpi.icon || "📊"}</span>${esc(title)}</div>
					<div class="oxd-kpi-value">${esc(String(kpi.value ?? 0))}</div>
				</div>`);
		});
		return $grid;
	}

	function renderQuickActions(actions) {
		if (!actions || !actions.length) return $("<div></div>");
		const $row = $('<div class="oxd-actions"></div>');
		actions.forEach((act) => {
			const label = t(act.label_ar || act.label, act.label_en || act.label);
			$row.append(`
				<a class="oxd-action" href="${esc(act.route)}" data-oxd-route="${esc(act.route)}">
					<span class="oxd-action-icon">${act.icon || "⚡"}</span>${esc(label)}
				</a>`);
		});
		return $row;
	}

	function renderListPanel(titleAr, titleEn, rows, labelField) {
		if (!rows || !rows.length) return $("<div></div>");
		const $panel = $(`<div class="oxd-panel"><h5>${esc(t(titleAr, titleEn))}</h5></div>`);
		const $list = $('<ul class="oxd-list"></ul>');
		rows.slice(0, 8).forEach((row) => {
			const label =
				row[labelField] ||
				row.task_title ||
				row.legal_case ||
				row.applicant_name ||
				row.description ||
				row.name ||
				"-";
			$list.append(`<li>${esc(String(label))}</li>`);
		});
		if (rows.length > 8) {
			$list.append(`<li class="oxd-empty">${esc(t(`+${rows.length - 8} أخرى`, `+${rows.length - 8} more`))}</li>`);
		}
		$panel.append($list);
		return $panel;
	}

	function renderCharts(charts) {
		if (!charts || !charts.length) return $("<div></div>");
		const $wrap = $('<div class="oxd-charts"></div>');
		charts.forEach((ch) => {
			const title = t(ch.title_ar, ch.title_en);
			const $card = $(`<div class="oxd-chart-card"><h5>${esc(title)}</h5><div class="oxd-chart-body"></div></div>`);
			const $body = $card.find(".oxd-chart-body");
			const chartData = ch.data || ch.chart_data || null;
			if (chartData && frappe.Chart) {
				try {
					new frappe.Chart($body[0], {
						title: "",
						data: chartData,
						type: ch.type || "bar",
						height: 200,
						colors: ["#166e63", "#b45309", "#3d6b8e", "#3f7d4e"],
					});
				} catch (e) {
					$body.html(`<div class="oxd-chart-placeholder">${esc(title)}</div>`);
				}
			} else {
				$body.html(`<div class="oxd-chart-placeholder">${esc(title)} — ${esc(ch.type || "chart")}</div>`);
			}
			$wrap.append($card);
		});
		return $wrap;
	}

	function renderOperationalMenu(sections) {
		if (!sections || !sections.length) return $("<div></div>");
		const $root = $('<div></div>');
		sections.forEach((section) => {
			const items = (section.items || []).filter((i) => i.route);
			if (!items.length) return;
			const $sec = $(`<div class="oxd-menu-section"><h5>${esc(t(section.title_ar, section.title_en))}</h5></div>`);
			const $grid = $('<div class="oxd-menu-grid"></div>');
			items.forEach((item) => {
				const label = t(item.label_ar, item.label_en);
				$grid.append(`
					<a class="oxd-menu-link" href="${esc(item.route)}" data-oxd-route="${esc(item.route)}">
						<span class="oxd-menu-icon">${item.icon || "▫️"}</span>
						<span>${esc(label)}</span>
					</a>`);
			});
			$sec.append($grid);
			$root.append($sec);
		});
		return $root;
	}

	function renderPortalGrid(groups) {
		const admin = true; // grid shows role portals; filtering already applied server-side
		const filtered = filterGroups(groups, admin);
		const portals = [];
		filtered.forEach((g) => (g.portals || []).forEach((p) => portals.push(p)));
		if (!portals.length) return $("<div></div>");
		const $grid = $('<div class="oxd-portal-grid"></div>');
		portals.forEach((portal) => {
			const $card = $(`
				<a class="oxd-portal-card" href="${esc(portal.route)}" data-oxd-route="${esc(portal.route)}">
					${renderIcon(portal, "oxd-portal-icon")}
					<h4>${esc(t(portal.label_ar, portal.label_en))}</h4>
					<p>${esc(t(portal.role_ar, portal.role_en))}</p>
				</a>`);
			$grid.append($card);
		});
		return $grid;
	}

	/* ---------------- normalization ---------------- */

	function normalizeDashboard(ctx) {
		const dash = (ctx && ctx.dashboard) || {};
		if (dash.kpis && (dash.work_queue || dash.pending_tasks || dash.approvals || dash.charts)) {
			return dash;
		}
		const kpis = (dash.kpis || (ctx && ctx.kpis) || []).map((kpi) => ({
			title_en: kpi.title_en || kpi.label_en,
			title_ar: kpi.title_ar || kpi.label_ar,
			value: kpi.value,
			icon: kpi.icon || "📊",
		}));
		const quick_actions = (dash.quick_actions || []).map((act) => ({
			label_en: act.label_en || act.label,
			label_ar: act.label_ar || act.label,
			route: act.route,
			icon: act.icon || "⚡",
		}));
		return {
			kpis,
			quick_actions,
			work_queue: dash.work_queue || dash.hearings || [],
			pending_tasks: dash.pending_tasks || dash.tasks || [],
			approvals: dash.approvals || dash.intake || [],
			charts: dash.charts || [],
		};
	}

	/* ---------------- renderers ---------------- */

	function renderWorkcenterBody($main, ctx, opts, refresh) {
		opts = opts || {};
		const dash = normalizeDashboard(ctx);

		if (opts.renderExtra) {
			opts.renderExtra($main, ctx, refresh);
		}

		if (ctx.primary_portal && !isAdmin(ctx)) {
			const pp = ctx.primary_portal;
			const $hint = $('<div class="oxd-hint"></div>');
			$hint.append(`<button type="button" class="oxd-btn oxd-btn-primary">${esc(t("فتح بوابتي", "Open My Portal"))}</button>`);
			$hint.find("button").on("click", () => navigateRoute(pp.route));
			$main.append($hint);
		}

		$main.append(renderKpis(dash.kpis));

		if (dash.quick_actions && dash.quick_actions.length) {
			const $sec = $('<div class="oxd-section"><div class="oxd-section-title">' + esc(t("إجراءات سريعة", "Quick Actions")) + "</div></div>");
			$sec.append(renderQuickActions(dash.quick_actions));
			$main.append($sec);
		}

		const $panels = $('<div class="oxd-panels"></div>');
		$panels.append(renderListPanel("قائمة العمل", "Work Queue", dash.work_queue, "name"));
		$panels.append(renderListPanel("مهام معلقة", "Pending Tasks", dash.pending_tasks, "description"));
		$panels.append(renderListPanel("موافقات", "Approvals", dash.approvals, "name"));
		if ($panels.children().length) {
			$main.append($panels);
		}

		const $charts = renderCharts(dash.charts);
		if ($charts.children().length) {
			$main.append($charts);
		}

		if ((ctx.menu_sections || []).length) {
			const $sec = $('<div class="oxd-section"><div class="oxd-section-title">' + esc(t("القوائم التشغيلية", "Operational Menus")) + "</div></div>");
			$sec.append(renderOperationalMenu(ctx.menu_sections));
			$main.append($sec);
		}

		const groups = ctx.grouped_portals || [];
		if (groups.length) {
			const $sec = $('<div class="oxd-section"><div class="oxd-section-title">' + esc(t("بوابات الأدوار", "Role Portals")) + "</div></div>");
			$sec.append(renderPortalGrid(groups));
			$main.append($sec);
		}
	}

	function renderWorkcenter($mount, ctx, opts, refresh) {
		opts = opts || {};
		const title = t(opts.title_ar || ctx.title_ar, opts.title_en || ctx.title_en) || opts.pageTitle || t("مركز العمل", "Workcenter");
		const subtitle = t(opts.subtitle_ar, opts.subtitle_en);
		const roleLabel = t(ctx.role_label_ar || ctx.role_ar, ctx.role_label_en || ctx.role_en);
		const currentRoute = opts.currentRoute || "";

		const $shell = $('<div class="oxd-shell"></div>');
		$shell.append(renderSidebar(filterGroups(ctx.grouped_portals || [], isAdmin(ctx)), currentRoute, ctx, {
			title,
			subtitle,
			icon: opts.icon || ctx.icon,
			backRoute: ctx.workcenter_route || currentRoute,
		}));

		const $main = $('<div class="oxd-main"></div>');
		const $header = $('<div class="oxd-header"></div>');
		const $titles = $("<div></div>");
		$titles.append(`<h3 class="oxd-title">${esc(title)}</h3>`);
		if (subtitle) $titles.append(`<p class="oxd-subtitle">${esc(subtitle)}</p>`);
		if (roleLabel) {
			$titles.append(`<p class="oxd-role-line">${esc(t("بوابة دور", "Role portal"))}: <strong>${esc(roleLabel)}</strong></p>`);
		}
		$header.append($titles);

		const $actions = $('<div class="oxd-header-actions"></div>');
		if (refresh) {
			$actions.append(`<button type="button" class="oxd-btn oxd-btn-ghost">${esc(t("تحديث", "Refresh"))}</button>`);
			$actions.find("button").on("click", refresh);
		}
		if (opts.websiteRoute) {
			$actions.append(`<a class="oxd-btn oxd-btn-primary" href="${esc(opts.websiteRoute)}">${esc(t("الموقع", "Website"))}</a>`);
		}
		if ($actions.children().length) $header.append($actions);
		$main.append($header);

		renderWorkcenterBody($main, ctx, opts, refresh);
		$shell.append($main);
		$mount.empty().append($shell);
		bindNav($shell);
	}

	function renderRolePortal($mount, ctx, opts) {
		opts = opts || {};
		const portal = ctx.portal || {};
		const title = t(portal.label_ar || ctx.title_ar, portal.label_en || ctx.title_en);
		const roleLabel = t(portal.role_ar || ctx.role_ar, portal.role_en || ctx.role_en);
		const currentRoute = opts.currentRoute || "";
		const dash = normalizeDashboard(ctx);

		const $shell = $('<div class="oxd-shell"></div>');
		$shell.append(renderSidebar(filterGroups(ctx.grouped_portals || [], isAdmin(ctx)), currentRoute, ctx, {
			title,
			icon: portal.icon || ctx.icon,
			backRoute: ctx.workcenter_route || currentRoute,
		}));

		const $main = $('<div class="oxd-main"></div>');
		$main.append(`<h3 class="oxd-title">${esc(title)}</h3>`);
		if (roleLabel) {
			$main.append(`<p class="oxd-role-line">${esc(t("بوابة دور", "Role portal"))}: <strong>${esc(roleLabel)}</strong></p>`);
		}
		$main.append(renderKpis(dash.kpis));

		if (dash.quick_actions && dash.quick_actions.length) {
			const $sec = $('<div class="oxd-section"><div class="oxd-section-title">' + esc(t("إجراءات سريعة", "Quick Actions")) + "</div></div>");
			$sec.append(renderQuickActions(dash.quick_actions));
			$main.append($sec);
		}

		const $panels = $('<div class="oxd-panels"></div>');
		$panels.append(renderListPanel("قائمة العمل", "Work Queue", dash.work_queue, "name"));
		$panels.append(renderListPanel("مهام معلقة", "Pending Tasks", dash.pending_tasks, "description"));
		$panels.append(renderListPanel("موافقات", "Approvals", dash.approvals, "name"));
		if ($panels.children().length) $main.append($panels);

		if ((ctx.menu_sections || []).length) {
			const $sec = $('<div class="oxd-section"><div class="oxd-section-title">' + esc(t("القوائم التشغيلية", "Operational Menus")) + "</div></div>");
			$sec.append(renderOperationalMenu(ctx.menu_sections));
			$main.append($sec);
		} else if ((ctx.quick_links || []).length) {
			const $sec = $('<div class="oxd-section"><div class="oxd-section-title">' + esc(t("اختصارات", "Quick Links")) + "</div></div>");
			$sec.append(renderQuickActions(ctx.quick_links));
			$main.append($sec);
		}

		$shell.append($main);
		$mount.empty().append($shell);
		bindNav($shell);
	}

	/* ---------------- public API ---------------- */

	function prepareMount(wrapper, title) {
		document.body.classList.add("omnexa-role-portal-active");
		$(wrapper).closest(".page-container").addClass("omnexa-role-portal-page");
		const page = frappe.ui.make_app_page({
			parent: wrapper,
			title: title || t("لوحة التحكم", "Dashboard"),
			single_column: true,
		});
		$(wrapper).find(".page-head").hide();
		return $(page.main);
	}

	function scrubLegacySidebars(wrapper) {
		document.body.classList.remove("legal-desk-active");
		document.body.classList.add("no-sidebar");
		document.body.setAttribute("data-sidebar", "0");
		const $scope = $(wrapper).closest(".page-container");
		$scope.find(".oj-shell > .oj-sidebar, aside.oj-sidebar").remove();
		$scope.find(".legal-desk-shell > .legal-desk-aside").remove();
		$(".desk-sidebar, .list-sidebar, .layout-side-section").hide();
	}

	function mount(wrapper, opts) {
		opts = opts || {};
		const currentRoute = `/app/${frappe.get_route_str().replace(/ /g, "-")}`;
		scrubLegacySidebars(wrapper);
		const $mount = prepareMount(wrapper, opts.pageTitle || t("لوحة التحكم", "Dashboard"));

		function load() {
			$mount.html(`<div class="oxd-loading">${esc(t("جاري التحميل...", "Loading..."))}</div>`);
			let callSpec = null;
			if (opts.context && typeof opts.context === "object" && !opts.context.method) {
				render(opts.context);
				return;
			}
			if (opts.context && opts.context.method) {
				callSpec = { method: opts.context.method, args: opts.context.args || {} };
			} else {
				callSpec = opts.callSpec || null;
			}
			if (!callSpec) {
				$mount.html(`<div class="oxd-error">${esc(t("لا يوجد مصدر بيانات", "No data source"))}</div>`);
				return;
			}
			frappe.call({
				method: callSpec.method,
				args: callSpec.args,
				callback(r) {
					if (r.exc) {
						$mount.html(`<div class="oxd-error">${esc(t("تعذّر تحميل اللوحة", "Failed to load dashboard"))}</div>`);
						return;
					}
					render(r.message || {});
				},
			});
		}

		function render(ctx) {
			if (opts.role) {
				renderRolePortal($mount, ctx, { ...opts, currentRoute });
			} else {
				renderWorkcenter($mount, ctx, { ...opts, currentRoute }, load);
			}
		}

		load();
	}

	omnexa_desk.mount = mount;
	omnexa_desk.renderWorkcenter = renderWorkcenter;
	omnexa_desk.renderRolePortal = renderRolePortal;
	omnexa_desk.t = t;
	omnexa_desk.esc = esc;
	omnexa_desk.navigateRoute = navigateRoute;
	omnexa_desk.filterGroups = filterGroups;
	omnexa_desk.normalizeDashboard = normalizeDashboard;
})();
