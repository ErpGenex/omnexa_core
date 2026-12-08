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
				// Clear activity when company changes
				$(activity_field).val("").trigger("change");
			});

			// Branch change → filter Activity
			$(branch_field).on("change", function() {
				const branch = $(this).val();
				self.filter_activities(branch, activity_field);
			});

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
			// Clear branch options if no company
			this.update_select_options(branch_field, []);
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
					const options = r.message.map(b => ({
						value: b.name,
						label: b.name + (b.branch_name ? " - " + b.branch_name : "")
					}));
					self.update_select_options(branch_field, options);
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
			// Clear activity options if no branch
			this.update_select_options(activity_field, []);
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
					// Get activity details
					const activity_names = r.message.map(ba => ba.activity);
					frappe.call({
						method: "frappe.get_list",
						args: {
							doctype: "Activity",
							filters: { name: ["in", activity_names] },
							fields: ["name", "activity_name"],
							order_by: "name asc"
						},
						callback: function(r2) {
							if (r2.message) {
								const options = r2.message.map(a => ({
									value: a.name,
									label: a.name + (a.activity_name ? " - " + a.activity_name : "")
								}));
								self.update_select_options(activity_field, options);
							}
						}
					});
				} else {
					// No activities for this branch
					self.update_select_options(activity_field, []);
				}
			}
		});
	},

	/**
	 * Update select field options
	 * @param {jQuery} field - Field element
	 * @param {Array} options - Array of {value, label} objects
	 */
	update_select_options: function(field, options) {
		// For frappe Link fields, we need to use the autocomplete widget
		const autocomplete = field.data("autocomplete");
		if (autocomplete) {
			// Update autocomplete source
			autocomplete.options.source = options.map(o => o.value);
			autocomplete.update();
		} else {
			// Fallback: replace select options if it's a standard select
			const select = field.find("select");
			if (select.length > 0) {
				select.empty();
				options.forEach(function(opt) {
					select.append($("<option>", { value: opt.value, text: opt.label }));
				});
			}
		}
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
