// Route aliases: legacy/alternate desk paths -> canonical routes.
// Uses frappe.re_route (Frappe's built-in rename map) so old links keep working.
(function () {
	"use strict";
	if (typeof frappe === "undefined") return;

	// frappe.re_route matches the FULL sub_path (e.g. "app/hr"), so keys must
	// include the "app/" prefix — bare slugs never match.
	const ALIASES = {
		"app/human-resources": "app/hr",
		"app/human_resources": "app/hr",
		"app/specialized-services": "app/services",
		"app/specialized_services": "app/services",
		"app/education-&-healthcare": "app/education",
		"app/education_&_healthcare": "app/education",
	};

	frappe.re_route = frappe.re_route || {};
	Object.keys(ALIASES).forEach(function (from) {
		if (frappe.re_route[from] === undefined) {
			frappe.re_route[from] = ALIASES[from];
		}
	});

	// Strict light theme: Frappe's theme_switcher can set data-theme-mode="automatic"
	// which follows prefers-color-scheme and renders a dark desk. Force light on boot.
	function enforceLightTheme() {
		const root = document.documentElement;
		if (root.getAttribute("data-theme-mode") !== "light") {
			root.setAttribute("data-theme-mode", "light");
		}
		if (root.getAttribute("data-egx-theme") !== "light") {
			root.setAttribute("data-egx-theme", "light");
		}
		if (frappe.ui && frappe.ui.set_theme) {
			frappe.ui.set_theme("light");
		} else {
			root.setAttribute("data-theme", "light");
		}
	}
	if (document.readyState === "loading") {
		document.addEventListener("DOMContentLoaded", enforceLightTheme);
	} else {
		enforceLightTheme();
	}
	if (frappe.ready) {
		frappe.ready(enforceLightTheme);
	}

	// Strict enforcement this phase: revert any dark theme application.
	const observer = new MutationObserver(function () {
		const el = document.documentElement;
		const mode = el.getAttribute("data-theme-mode");
		const theme = el.getAttribute("data-theme");
		const egx = el.getAttribute("data-egx-theme");
		if (mode === "dark" || mode === "automatic" || theme === "dark" || egx === "dark") {
			enforceLightTheme();
		}
	});
	observer.observe(document.documentElement, {
		attributes: true,
		attributeFilter: ["data-theme-mode", "data-theme", "data-egx-theme"],
	});
})();
