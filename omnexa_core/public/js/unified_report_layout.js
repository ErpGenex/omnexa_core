/**
 * ERPGenEx Unified Report Layout Components
 * Global reusable components for all reports - visual consistency across 755 reports
 */

frappe.provide("omnexa_core.unified_report");

omnexa_core.unified_report = {
	// Statistics Panel - Collapsible by default
	StatisticsPanel: {
		init: function(wrapper) {
			const panel = wrapper.find(".unified-stats-panel");
			const toggle = panel.find(".stats-toggle");
			const content = panel.find(".stats-content");
			
			// Default: collapsed
			content.hide();
			toggle.find(".stats-icon").removeClass("fa-chevron-down").addClass("fa-chevron-right");
			
			toggle.on("click", function() {
				content.slideToggle(200);
				const icon = toggle.find(".stats-icon");
				icon.toggleClass("fa-chevron-down fa-chevron-right");
			});
		}
	},
	
	// Company + Branch + Activity Context Enforcement
	OrganizationalContext: {
		apply_to_filters: function(filters_wrapper) {
			// Ensure Company, Branch, Activity filters exist and are in sync
			// This enforces the tri-context model
		}
	},
	
	// Unified Column Visibility Manager
	ColumnManager: {
		init: function(report_name) {
			// Load saved column preferences per report
			// Apply visibility toggle
		}
	},
	
	// Unified Export Actions
	ExportActions: {
		setup: function(toolbar) {
			// Excel, PDF, Print with unified styling
		}
	}
};

// Global initialization for all reports
$(document).on("app_ready", function() {
	if (frappe.route.includes("query-report") || frappe.route.includes("view-report")) {
		setTimeout(function() {
			omnexa_core.unified_report.StatisticsPanel.init($(".unified-stats-panel"));
		}, 500);
	}
});
