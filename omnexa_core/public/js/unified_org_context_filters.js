/**
 * ERPGenEx Unified Organizational Context Filters
 * Dynamic cascading filters for reports: Company → Branch → Activity
 * Uses same API as top-bar context switcher for consistency
 */

frappe.provide("omnexa_core.unified_org_context");

omnexa_core.unified_org_context = {
	/**
	 * Initialize dynamic filters for a report
	 */
	init: function() {
		this.setup_cascading_filters();
	},

	/**
	 * Setup cascading filters: Company → Branch → Activity
	 */
	setup_cascading_filters: function() {
		const self = this;
		let attempts = 0;

		// Poll until the report filter controls are rendered (they mount async).
		const try_setup = function() {
			attempts += 1;
			const company_field = self.get_filter_field("company");
			const branch_field = self.get_filter_field("branch");
			const activity_field = self.get_filter_field("activity");

			if (!company_field || !branch_field || !activity_field) {
				if (attempts < 30) {
					setTimeout(try_setup, 400);
				}
				return;
			}

			// Avoid double-binding when init runs again on the same DOM.
			if (company_field.data("omnexa-cascade-bound")) {
				return;
			}
			company_field.data("omnexa-cascade-bound", true);

			// Company change → filter Branch
			$(company_field).on("change", function() {
				const company = $(this).val();
				self.filter_branches(company, branch_field);
				// Clear branch and activity when company changes
				$(branch_field).val("").trigger("change");
				$(activity_field).val("").trigger("change");
			});

			// Branch change → filter Activity
			$(branch_field).on("change", function() {
				const branch = $(this).val();
				const company = $(company_field).val();
				const viewAll = branch === "__ALL__";
				self.filter_activities(company, branch, viewAll || !branch, activity_field);
				// Clear activity when branch changes
				$(activity_field).val("").trigger("change");
			});

			// Activity validation before report runs
			$(activity_field).on("blur", function() {
				const activity = $(this).val();
				const allowed = $(this).data("allowed-activities") || [];
				if (activity && allowed.length > 0 && !allowed.includes(activity)) {
					frappe.msgprint(__("This activity is not assigned to the selected branch. Please select a valid activity."));
					$(this).val("");
				}
			});

			// Initial load: filter based on current values
			const company = $(company_field).val();
			const branch = $(branch_field).val();
			if (company) {
				self.filter_branches(company, branch_field);
			}
			if (branch) {
				const viewAll = branch === "__ALL__";
				self.filter_activities(company, branch, viewAll, activity_field);
			}

			console.log("Dynamic org context filters initialized");
		};

		try_setup();
	},

	/**
	 * Get filter field by fieldname
	 * @param {string} fieldname - Field name (company, branch, activity)
	 * @returns {jQuery} Field element
	 */
	get_filter_field: function(fieldname) {
		return $('[data-fieldname="' + fieldname + '"]').first();
	},

	/**
	 * Filter branches by company using session_context API
	 * @param {string} company - Selected company
	 * @param {jQuery} branch_field - Branch field element
	 */
	filter_branches: function(company, branch_field) {
		if (!company) {
			branch_field.val("");
			return;
		}

		frappe.call({
			method: "omnexa_core.omnexa_core.session_context.get_branches_for_company",
			args: { company },
			callback: function(r) {
				if (r.message) {
					// Store allowed branches in data attribute for validation
					branch_field.data("allowed-branches", r.message.map(b => b.name));
				}
			}
		});
	},

	/**
	 * Filter activities by branch or company using session_context API
	 * @param {string} company - Selected company
	 * @param {string} branch - Selected branch
	 * @param {boolean} viewAll - Whether all branches view
	 * @param {jQuery} activity_field - Activity field element
	 */
	filter_activities: function(company, branch, viewAll, activity_field) {
		if (!company) {
			activity_field.val("");
			return;
		}

		const args = viewAll ? { company } : { branch };
		
		frappe.call({
			method: "omnexa_core.omnexa_core.session_context.get_activities_for_branch",
			args: args,
			callback: function(r) {
				if (r.message && r.message.length > 0) {
					// Store allowed activities in data attribute for validation
					const activity_names = r.message.map(a => a.name);
					activity_field.data("allowed-activities", activity_names);
				} else {
					activity_field.data("allowed-activities", []);
				}
			}
		});
	},

	/**
	 * Validate activity selection before report execution
	 * @param {jQuery} activity_field - Activity field element
	 * @param {jQuery} branch_field - Branch field element
	 * @returns {boolean} True if valid
	 */
	validate_activity: function(activity_field, branch_field) {
		const activity = $(activity_field).val();
		const branch = $(branch_field).val();
		const allowed = $(activity_field).data("allowed-activities") || [];
		
		if (activity && branch && allowed.length > 0 && !allowed.includes(activity)) {
			frappe.msgprint(__("Activity '{0}' is not assigned to Branch '{1}'. Please select a valid activity or clear the filter.").format(activity, branch));
			return false;
		}
		
		return true;
	}
};

function omnexa_is_report_route() {
	if (!frappe.route || frappe.route.length === 0) {
		return false;
	}
	const route_str = frappe.route.join("/");
	return route_str.includes("query-report") || route_str.includes("view-report");
}

function omnexa_init_report_filters() {
	if (omnexa_is_report_route()) {
		setTimeout(function() {
			omnexa_core.unified_org_context.init();
		}, 800);
	}
}

// Auto-initialize on query report pages — app_ready covers first load,
// router change covers in-app navigation between reports.
$(document).on("app_ready", omnexa_init_report_filters);
if (window.frappe && frappe.router && frappe.router.on) {
	frappe.router.on("change", omnexa_init_report_filters);
}
