/* Portal runtime shell — renders any published Portal from the registry.
 * Route: /app/portal-view/<portal_id_or_route>
 * Config shape follows the multi_portal role config (sidebar/dashboard/
 * quick_actions) so imported portals render without engine changes.
 */
frappe.pages["portal-view"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Portal"),
		single_column: true,
	});
	page.main.addClass("portal-view");

	const API = "omnexa_core.omnexa_core.portal_api";
	const route = (frappe.get_route() || []).slice(1).join("/") || frappe.route_options?.portal;

	frappe.call({
		method: API + ".portal_detail",
		args: { portal: route },
		freeze: true,
		callback: (r) => {
			const p = r.message;
			if (!p) return;
			page.set_title(p.title_ar && frappe.boot.lang === "ar" ? p.title_ar : p.title);
			render(page, p);
		},
		error: () => {
			page.main.html(`<div class="text-muted" style="padding:40px">${__("Portal not found or access denied.")}</div>`);
		},
	});
};

function render(page, portal) {
	const cfg = portal.config || {};
	const roleCfg = (cfg.role_configs || {})[portal.portal_id]
		|| (cfg.role_configs || {})[portal.name]
		|| Object.values(cfg.role_configs || {})[0]
		|| {};
	const sidebar = roleCfg.sidebar || cfg.sidebar || {};
	const sections = Array.isArray(sidebar) ? [{ items: sidebar }] : (sidebar.sections || []);
	const dashboard = roleCfg.dashboard || cfg.dashboard || {};
	const kpis = dashboard.kpis || [];
	const actions = dashboard.quick_actions || [];

	const $wrap = $(`<div style="display:flex;gap:16px;align-items:flex-start">
		<div class="portal-side" style="width:230px;flex:none"></div>
		<div style="flex:1;min-width:0"></div>
	</div>`).appendTo(page.main);

	// sidebar
	const $side = $wrap.find(".portal-side");
	$side.append(`<div class="portal-card" style="background:#fff;border:1px solid #E2E6EF;border-radius:10px;padding:10px">
		<div style="font-weight:700;padding:6px 8px">${frappe.utils.escape_html(portal.title)}</div></div>`);
	sections.forEach((section) => {
		if (section.title) {
			$side.append(`<div style="font-size:11px;font-weight:600;color:#8A94A6;text-transform:uppercase;padding:10px 8px 4px">${frappe.utils.escape_html(section.title)}</div>`);
		}
		(section.items || []).forEach((item) => {
			const label = item.title || item.label || item.name || "";
			const href = item.route || item.href || (item.doctype ? `/app/${frappe.router.slug(item.doctype)}` : "#");
			$side.append(`<a class="portal-nav-item" href="${frappe.utils.escape_html(href)}" style="display:flex;gap:8px;align-items:center;padding:8px 10px;border-radius:6px;color:#3D4A5C;text-decoration:none">${item.icon ? `<span>${frappe.utils.escape_html(item.icon)}</span>` : ""}<span>${frappe.utils.escape_html(label)}</span></a>`);
		});
	});

	// dashboard
	const $main = $wrap.children().last();
	if (kpis.length) {
		$main.append(`<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(180px,1fr));gap:12px;margin-bottom:16px"></div>`);
		const $grid = $main.children().last();
		kpis.forEach((k) => {
			$grid.append(`<div class="portal-card" style="background:#fff;border:1px solid #E2E6EF;border-radius:10px;padding:14px">
				<div style="font-size:12px;color:#596575">${frappe.utils.escape_html(k.title || k.id || "")}</div>
				<div style="font-size:22px;font-weight:700;color:#172333">—</div></div>`);
		});
	}
	if (actions.length) {
		$main.append(`<div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:16px"></div>`);
		const $acts = $main.children().last();
		actions.forEach((a) => {
			const dt = a.doctype ? `/app/${frappe.router.slug(a.doctype)}/new` : "#";
			$acts.append(`<a class="btn btn-primary btn-sm" href="${dt}">${frappe.utils.escape_html(a.title || a.id || "")}</a>`);
		});
	}
	$main.append(`<div class="text-muted" style="padding:20px">${__("Portal engine: {0} · version {1}").format(escape(portal.engine || ""), portal.version || 1)}</div>`);
}
