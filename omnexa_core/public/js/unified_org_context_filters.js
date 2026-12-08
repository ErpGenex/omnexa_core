/**
 * ERPGenEx Unified Organizational Context Filters
 * Dynamic cascading filters for reports: Company → Branch → Activity
 * Mimics the top-bar context switcher behavior
 */

frappe.provide("omnexa_core.unified_org_context");

omnexa_core.unified_org_context = {
	/**
	 * Initialize dynamic filters for a report
	 * @param {string} report_name - Name of the report
	 */
	init: function(report_name) {
		this.setup_cascading_filters();
	},

	/**
	 * Setup cascading filters: Company → Branch → Activity
	 */
	setup_cascading_filters: function() {
		const self = this;
		
		// Wait for filters to render
		setTimeout(function() {
			const company_field = self.get_filter_field("company");
			const branch_field = self.get_filter_field("branch");
			const activity_field = self.get_filter_field("activity");

			if (!company_field || !branch_field || !activity_field) {
				console.log("Not all org context filters found, skipping dynamic setup");
				return;
			}

			// Company change → filter Branch
			$(company_field).on("change", function() {
				const company = $(this).val();
				self.filter_branches(company, branch_field);
				// Clear branch and activity when company changes
				$(branch_field).val("");
				$(activity_field).val("");
			});

			// Branch change → filter Activity
			$(branch_field).on("change", function() {
				const branch = $(this).val();
				self.filter_activities(branch, activity_field);
				// Clear activity when branch changes
				$(activity_field).val("");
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

			// Override report run to validate before execution
			const original_run_report = window.run_report || frappe.query_report.run;
			if (original_run_report) {
				window.run_report = function() {
					const activity = $(activity_field).val();
					const branch = $(branch_field).val();
					const allowed = $(activity_field).data("allowed-activities") || [];
					
					if (activity && branch && allowed.length > 0 && !allowed.includes(activity)) {
						frappe.msgprint(__("Activity '{0}' is not assigned to Branch '{1}'. Please select a valid activity or clear the filter.").format(activity, branch));
						return;
					}
					
					return original_run_report.apply(this, arguments);
				};
			}

			// Initial load: filter based on current values
			if ($(company_field).val()) {
				self.filter_branches($(company_field).val(), branch_field);
			}
			if ($(branch_field).val()) {
				self.filter_activities($(branch_field).val(), activity_field);
			}

			console.log("Dynamic org context filters initialized");
		}, 1000);
	},

	/**
	 * Get filter field by fieldname
	 * @param {string} fieldname - Field name (company, branch, activity)
	 * @returns {jQuery} Field element
	 */
	get_filter_field: function(fieldname) {
		// Try different selectors for query report
		return $('[data-fieldname="' + fieldname + '"]').first();
	},

	/**
	 * Filter branches by company
	 * @param {string} company - Selected company
	 * @param {jQuery} branch_field - Branch field element
	 */
	filter_branches: function(company, branch_field) {
		if (!company) {
			// Clear branch selection if no company
			branch_field.val("");
			return;
		}

		const self = this;
		frappe.call({
			method: "frappe.get_list",
			args: {
				doctype: "Branch",
				filters: { company: company },
				fields: ["name", "branch_name"],
				order_by: "name asc"
			},
			callback: function(r) {
				if (r.message) {
					// Store allowed branches in data attribute for validation
					branch_field.data("allowed-branches", r.message.map(b => b.name));
				}
			}
		});
	},

	/**
	 * Filter activities by branch (from Branch Activity)
	 * @param {string} branch - Selected branch
	 * @param {jQuery} activity_field - Activity field element
	 */
	filter_activities: function(branch, activity_field) {
		if (!branch) {
			// Clear activity selection if no branch
			activity_field.val("");
			return;
		}

		const self = this;
		frappe.call({
			method: "frappe.get_list",
			args: {
				doctype: "Branch Activity",
				filters: { branch: branch },
				fields: ["activity"],
				order_by: "activity asc"
			},
			callback: function(r) {
				if (r.message && r.message.length > 0) {
					// Store allowed activities in data attribute for validation
					const activity_names = r.message.map(ba => ba.activity);
					activity_field.data("allowed-activities", activity_names);
				} else {
					// No activities for this branch
					activity_field.data("allowed-activities", []);
				}
			}
		});
	}
};

// Auto-initialize on query report pages
$(document).on("app_ready", function() {
	if (frappe.route && frappe.route.length > 0) {
		const route_str = frappe.route.join("/");
		if (route_str.includes("query-report") || route_str.includes("view-report")) {
			setTimeout(function() {
				omnexa_core.unified_org_context.init();
			}, 1500);
		}
	}
});
