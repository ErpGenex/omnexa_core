/* global frappe */
// Desk route aliases — canonical workspace slugs.
// frappe.re_route is consulted by frappe.router.route() before rendering:
// a matching sub_path is replaced via frappe.set_route, so the URL bar
// ends up on the canonical route (e.g. /app/hr).
(function () {
	"use strict";

	const ROUTE_ALIASES = {
		// Legacy "Human Resources" workspace (module Omnexa Core) -> canonical HR workspace
		"human-resources": "hr",
		// "Education & Healthcare" group workspace -> canonical Education workspace
		"education-&-healthcare": "education",
		// "Specialized Services" group workspace -> canonical Services workspace
		"specialized-services": "services",
		// Sparse legacy workspace duplicates -> rich canonical workspaces
		"maintenance": "maintenance-core",
		"real-estate-development": "re-development",
		"real-estate-sales": "re-marketing",
		// /app/dashboard is claimed by the unused core DocType "Dashboard";
		// the main desk workspace titled "Dashboard" lives at Dashboard Home.
		"dashboard": "dashboard-home",
	};

	function apply() {
		if (typeof frappe === "undefined" || !frappe.re_route) return false;
		Object.keys(ROUTE_ALIASES).forEach((from) => {
			frappe.re_route[from] = ROUTE_ALIASES[from];
		});
		return true;
	}

	if (!apply()) {
		const timer = setInterval(() => {
			if (apply()) clearInterval(timer);
		}, 100);
		setTimeout(() => clearInterval(timer), 10000);
	}
})();
