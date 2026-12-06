// Route aliases: legacy/alternate desk paths -> canonical routes.
// Uses frappe.re_route (Frappe's built-in rename map) so old links keep working.
(function () {
	"use strict";
	if (typeof frappe === "undefined") return;

	const ALIASES = {
		"human-resources": "hr",
		"human_resources": "hr",
		"specialized-services": "services",
		"specialized_services": "services",
		"education-&-healthcare": "education",
		"education_&_healthcare": "education",
	};

	frappe.re_route = frappe.re_route || {};
	Object.keys(ALIASES).forEach(function (from) {
		if (frappe.re_route[from] === undefined) {
			frappe.re_route[from] = ALIASES[from];
		}
	});
})();
