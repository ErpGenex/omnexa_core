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
				const company = $(company_field).val();
				const viewAll = $(branch_field).val() === "__ALL__";
				self.filter_activities(company, branch, viewAll, activity_field);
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
		}, 1000);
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
					// Store allowed branches in data attribute
					branch_field.data("allowed-branches", r.message.map(b => b.name));
					
					// Update Link field options if it's a standard Frappe Link widget
					self.update_link_field_options(branch_field, "Branch", r.message.map(b => b.name));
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
					// Store allowed activities in data attribute
					const activity_names = r.message.map(a => a.name);
					activity_field.data("allowed-activities", activity_names);
					
					// Update Link field options if it's a standard Frappe Link widget
					self.update_link_field_options(activity_field, "Activity", activity_names);
				} else {
					activity_field.data("allowed-activities", []);
				}
			}
		});
	},

	/**
	 * Update Link field options (for Frappe Link widgets)
	 * @param {jQuery} field - Field element
	 * @param {string} doctype - Target doctype
	 * @param {Array} allowed_values - Array of allowed values
	 */
	update_link_field_options: function(field, doctype, allowed_values) {
		// For Frappe Link fields, we need to intercept the autocomplete search
		// This is a simplified approach - full implementation would require Frappe control API
		// For now, we'll just store the allowed values for validation
		field.data("allowed-values", allowed_values);
		field.data("target-doctype", doctype);
		
		// If it's a standard select element, update options
		const select = field.find("select");
		if (select.length > 0) {
			select.empty();
			select.append(`<option value="">${__("Select")} ${__(doctype)}</option>`);
			allowed_values.forEach(val => {
				select.append(`<option value="${val}">${val}</option>`);
			});
		}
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
