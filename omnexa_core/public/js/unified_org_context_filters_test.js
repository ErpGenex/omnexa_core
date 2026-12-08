/**
 * Tests for Unified Org Context Filters
 * Tests dynamic cascading filters: Company → Branch → Activity
 */

frappe.provide("omnexa_core.unified_org_context_tests");

omnexa_core.unified_org_context_tests = {
	/**
	 * Test that filters are found correctly
	 */
	test_filter_detection: function() {
		const company_field = omnexa_core.unified_org_context.get_filter_field("company");
		const branch_field = omnexa_core.unified_org_context.get_filter_field("branch");
		const activity_field = omnexa_core.unified_org_context.get_filter_field("activity");
		
		console.log("Filter fields detected:", {
			company: !!company_field,
			branch: !!branch_field,
			activity: !!activity_field
		});
		
		return !!company_field && !!branch_field && !!activity_field;
	},

	/**
	 * Test branch filtering by company
	 */
	test_branch_filtering: function(company) {
		const branch_field = omnexa_core.unified_org_context.get_filter_field("branch");
		if (!branch_field) return;
		
		omnexa_core.unified_org_context.filter_branches(company, branch_field);
		
		setTimeout(function() {
			const allowed_branches = $(branch_field).data("allowed-branches") || [];
			console.log("Allowed branches for company:", company, allowed_branches);
		}, 1000);
	},

	/**
	 * Test activity filtering by branch
	 */
	test_activity_filtering: function(company, branch, viewAll) {
		const activity_field = omnexa_core.unified_org_context.get_filter_field("activity");
		if (!activity_field) return;
		
		omnexa_core.unified_org_context.filter_activities(company, branch, viewAll, activity_field);
		
		setTimeout(function() {
			const allowed_activities = $(activity_field).data("allowed-activities") || [];
			console.log("Allowed activities for branch:", branch, allowed_activities);
		}, 1000);
	},

	/**
	 * Test activity validation
	 */
	test_activity_validation: function(activity, branch) {
		const activity_field = omnexa_core.unified_org_context.get_filter_field("activity");
		const branch_field = omnexa_core.unified_org_context.get_filter_field("branch");
		
		if (!activity_field || !branch_field) return;
		
		$(activity_field).val(activity);
		$(branch_field).val(branch);
		
		const is_valid = omnexa_core.unified_org_context.validate_activity(activity_field, branch_field);
		console.log("Activity validation result:", is_valid);
		
		return is_valid;
	},

	/**
	 * Run all tests
	 */
	run_all_tests: function() {
		console.log("=== Running Unified Org Context Filter Tests ===");
		
		const filter_detection = this.test_filter_detection();
		console.log("Filter detection:", filter_detection ? "PASS" : "FAIL");
		
		// Manual tests with actual data
		if (filter_detection) {
			// Test with first available company
			const company_field = omnexa_core.unified_org_context.get_filter_field("company");
			const first_company = $(company_field).val();
			
			if (first_company) {
				this.test_branch_filtering(first_company);
				
				setTimeout(function() {
					const branch_field = omnexa_core.unified_org_context.get_filter_field("branch");
					const first_branch = $(branch_field).val();
					
					if (first_branch) {
						this.test_activity_filtering(first_company, first_branch, false);
					}
				}.bind(this), 2000);
			}
		}
		
		console.log("=== Tests Complete ===");
	}
};

// Expose for manual testing
global.omnexaCoreOrgContextTests = omnexa_core.unified_org_context_tests;

console.log("Unified Org Context Filter Tests loaded. Run: omnexaCoreOrgContextTests.run_all_tests()");
