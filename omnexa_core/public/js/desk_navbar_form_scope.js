/* global frappe */
// All desk screens: company/branch come from navbar context; hide those fields everywhere.

(function () {
	"use strict";

	const SKIP_DOCTYPES = new Set([
		"Company",
		"Branch",
		"User",
		"User Branch Access",
		"Global Defaults",
		"System Settings",
		"Navbar Settings",
	]);

	// DocTypes where the ``activity`` dimension is the subject of the screen
	// itself (activity administration) — mirrors
	// static_activity_guard.ADMIN_ACTIVITY_DOCTYPES + org_scope exemptions.
	const ACTIVITY_SCOPE_SKIP_DOCTYPES = new Set([
		...SKIP_DOCTYPES,
		"Activity",
		"Branch Activity",
		"Activity Manifest",
		"Activity Template",
		"Activity Field Visibility",
		"Role Template Activity",
		"Workflow Template",
	]);

	const SCOPE_FIELDS = ["company", "branch"];
	const ACTIVITY_FIELD = "activity";

	function activate_scope_body_class() {
		document.body.classList.add("omnexa-navbar-scope-active");
	}

	function fetch_navbar_defaults(callback) {
		frappe.call({
			method: "omnexa_core.omnexa_core.user_context.get_navbar_form_defaults",
			callback(r) {
				callback((r && r.message) || {});
			},
		});
	}

	function resolve_scope_values(defaults) {
		const scope = frappe.omnexa_core?.view_scope?.get?.() || {};
		return {
			company: defaults?.company || scope.company || "",
			branch:
				defaults?.branch ||
				(scope.view_all_branches ? defaults?.branch || "" : scope.branch || defaults?.branch || ""),
			activity: scope.activity || "",
			view_all_branches: Boolean(scope.view_all_branches),
		};
	}

	function hide_control(control) {
		if (!control) return;
		try {
			control.df.hidden = 1;
			control.df.read_only = 1;
			if (control.$wrapper) control.$wrapper.hide();
			if (control.wrapper) control.wrapper.classList.add("hidden");
		} catch (e) {
			/* ignore */
		}
	}

	function hide_scope_field(frm, fieldname) {
		if (!frm?.fields_dict?.[fieldname]) return;
		try {
			frm.set_df_property(fieldname, "hidden", 1);
			frm.set_df_property(fieldname, "read_only", 1);
			hide_control(frm.fields_dict[fieldname]);
		} catch (e) {
			/* ignore */
		}
	}

	function set_scope_values(frm, values) {
		if (!frm) return;
		if (values?.company && frm.fields_dict.company && frm.doc.company !== values.company) {
			frm.set_value("company", values.company);
		}
		if (frm.fields_dict.branch) {
			const branch = values.branch || "";
			if (frm.doc.branch !== branch) {
				frm.set_value("branch", branch);
			}
		}
		if (
			values?.activity &&
			frm.fields_dict.activity &&
			frm.doc.activity !== values.activity
		) {
			frm.set_value("activity", values.activity);
		}
	}

	function hide_grid_scope_columns(frm) {
		if (!frm?.meta?.fields) return;
		frm.meta.fields.forEach((df) => {
			if (df.fieldtype !== "Table" || !df.fieldname) return;
			const grid = frm.fields_dict[df.fieldname]?.grid;
			if (!grid) return;
			SCOPE_FIELDS.forEach((fieldname) => {
				const has_field = (grid.docfields || []).some((row) => row.fieldname === fieldname);
				if (!has_field) return;
				try {
					grid.update_docfield_property(fieldname, "hidden", 1);
					grid.update_docfield_property(fieldname, "read_only", 1);
					grid.set_column_disp(fieldname, false);
				} catch (e) {
					/* ignore */
				}
			});
		});
	}

	function activity_scope_allowed(frm_doctype) {
		return Boolean(frm_doctype) && !ACTIVITY_SCOPE_SKIP_DOCTYPES.has(frm_doctype);
	}

	function hide_all_scope_fields(frm) {
		SCOPE_FIELDS.forEach((fieldname) => hide_scope_field(frm, fieldname));
		hide_grid_scope_columns(frm);
		if (activity_scope_allowed(frm?.doctype)) {
			hide_scope_field(frm, ACTIVITY_FIELD);
		}
	}

	function form_has_activity_field(frm) {
		const fields = frm?.meta?.fields || [];
		return fields.some(
			(df) =>
				df &&
				df.fieldname === ACTIVITY_FIELD &&
				df.fieldtype === "Link" &&
				df.options === "Activity"
		);
	}

	function form_has_activity_link(frm) {
		if (form_has_activity_field(frm)) return true;
		const fields = frm?.meta?.fields || [];
		for (const df of fields) {
			if (df.fieldtype !== "Table" || !df.options) continue;
			try {
				const child_meta = frappe.get_meta(df.options);
				const has = (child_meta?.fields || []).some(
					(f) =>
						f.fieldname === ACTIVITY_FIELD &&
						f.fieldtype === "Link" &&
						f.options === "Activity"
				);
				if (has) return true;
			} catch (e) {
				/* ignore */
			}
		}
		return false;
	}

	function form_has_scope_fields(frm) {
		if (!frm?.meta) return false;
		const fields = frm.meta.fields || [];
		if (fields.some((df) => df && SCOPE_FIELDS.includes(df.fieldname))) return true;
		if (form_has_activity_field(frm)) return true;
		return fields.some((df) => {
			if (df.fieldtype !== "Table" || !df.options) return false;
			try {
				const child_meta = frappe.get_meta(df.options);
				return SCOPE_FIELDS.some((fn) => child_meta?.has_field?.(fn));
			} catch (e) {
				return false;
			}
		});
	}

	function should_scope_form(frm) {
		if (!frm || !frm.meta) return false;
		if (SKIP_DOCTYPES.has(frm.doctype)) return false;
		return form_has_scope_fields(frm);
	}

	// ── Read-only organizational context strip (§3) ────────────────
	// Company stays hidden as a field; Branch & Activity are surfaced as
	// compact read-only chips so the scope is visible without taking space.

	function _ctx_chip(icon, label, value) {
		return (
			'<span class="egx-ctx-chip">' +
			'<i class="fa ' + icon + '"></i>' +
			'<span class="egx-ctx-label">' + frappe.utils.escape_html(__(label)) + ":</span>" +
			'<span class="egx-ctx-value">' + frappe.utils.escape_html(value || "—") + "</span>" +
			"</span>"
		);
	}

	function _form_context_signature(values) {
		return [values.company || "", values.branch || "", values.activity || ""].join("|");
	}

	function ensure_form_context_bar(frm, values) {
		if (!frm || !frm.page || !frm.page.wrapper) return;
		var $page = $(frm.page.wrapper);
		var sig = _form_context_signature(values);
		var $existing = $page.find(".unified-org-context").first();
		if ($existing.length && $existing.attr("data-egx-sig") === sig) return;
		$existing.remove();

		var bootCtx = (frappe.boot && frappe.boot.omnexa_view_context) || {};
		var company = values.company || bootCtx.company || "";
		var branch = values.view_all_branches
			? __("All Branches")
			: (bootCtx.branch_label || values.branch || "");
		var activity = values.activity
			? (bootCtx.selected_activity_label || values.activity)
			: __("All Authorized Activities");

		var bar = $(
			'<div class="unified-org-context egx-form-org-context" data-egx-sig="' +
				frappe.utils.escape_html(sig) + '" dir="auto">' +
				'<span class="egx-ctx-title"><i class="fa fa-sitemap"></i> ' +
				frappe.utils.escape_html(__("Organizational Context")) + "</span>" +
				_ctx_chip("fa-building", "Company", company || __("All Companies")) +
				_ctx_chip("fa-code-fork", "Branch", branch) +
				_ctx_chip("fa-bolt", "Activity", activity) +
				"</div>"
		);

		var $head = $page.find(".page-head").first();
		if ($head.length) {
			$head.after(bar);
		} else {
			$page.find(".layout-main-section, .form-layout").first().before(bar);
		}
	}

	function apply_navbar_scope_to_form(frm) {
		if (!should_scope_form(frm)) return;
		activate_scope_body_class();

		const scope = frappe.omnexa_core?.view_scope?.get?.() || {};
		const apply_values = (defaults) => {
			const values = resolve_scope_values(defaults);
			if (!values.company && !values.activity) return;
			set_scope_values(frm, values);
			hide_all_scope_fields(frm);
			ensure_form_context_bar(frm, values);
			if (form_has_activity_link(frm)) warm_activity_picker_cache(scope);
		};

		if (scope.company && !(scope.view_all_branches && frm.fields_dict.branch && !frm.doc.branch)) {
			apply_values({});
			return;
		}

		fetch_navbar_defaults(apply_values);
	}

	function hide_list_scope_field(listview, fieldname, value) {
		const field = listview.page?.fields_dict?.[fieldname];
		if (!field) return;
		if (value !== undefined && value !== null) field.set_value(value);
		hide_control(field);
	}

	function apply_navbar_scope_to_listview(listview) {
		if (!listview?.meta) return;
		const fields = listview.meta.fields || [];
		const hasCompany = fields.some((df) => df && df.fieldname === "company");
		const hasBranch = fields.some((df) => df && df.fieldname === "branch");
		if (!hasCompany && !hasBranch) return;

		activate_scope_body_class();
		const apply_values = (defaults) => {
			const values = resolve_scope_values(defaults);
			if (!values.company) return;
			hide_list_scope_field(listview, "company", values.company);
			if (hasBranch) hide_list_scope_field(listview, "branch", values.branch || "");
		};

		const scope = frappe.omnexa_core?.view_scope?.get?.() || {};
		if (scope.company && !scope.view_all_branches) {
			apply_values({});
			return;
		}
		fetch_navbar_defaults(apply_values);
	}

	function apply_navbar_scope_to_report(report) {
		if (!report || !Array.isArray(report.filters)) return;
		activate_scope_body_class();
		frappe.omnexa_core?.view_scope?.apply_to_report?.(report);
	}

	frappe.ui.form.on("*", {
		onload(frm) {
			apply_navbar_scope_to_form(frm);
		},
		refresh(frm) {
			apply_navbar_scope_to_form(frm);
		},
	});

	if (frappe.views?.ListView?.prototype?.setup_main_section) {
		const _setup_main_section = frappe.views.ListView.prototype.setup_main_section;
		frappe.views.ListView.prototype.setup_main_section = function () {
			return _setup_main_section.apply(this, arguments).then(() => {
				apply_navbar_scope_to_listview(this);
			});
		};
	}

	const report_proto = frappe.views?.QueryReport?.prototype;
	if (report_proto && !report_proto.__omnexa_navbar_scope_patched) {
		report_proto.__omnexa_navbar_scope_patched = true;
		const _setup_filters = report_proto.setup_filters;
		report_proto.setup_filters = function () {
			const out = _setup_filters.apply(this, arguments);
			frappe.after_ajax(() => apply_navbar_scope_to_report(this));
			apply_navbar_scope_to_report(this);
			return out;
		};
	}

	// Static/system activities (is_system=1) are settings-only and are NEVER
	// pickable in any picker — lists, grids, link fields, everywhere.
	// Company/Branch settings and activity-administration screens additionally
	// skip the company/branch scope restriction on dynamic activities.
	const ACTIVITY_PICKER_SKIP_DOCTYPES = new Set(["Branch Activity"]);

	function activity_picker_allowed(frm_doctype) {
		if (!frm_doctype) return true; // context-free pickers (pages/dialogs) restrict by default
		return !ACTIVITY_PICKER_SKIP_DOCTYPES.has(frm_doctype) && !SKIP_DOCTYPES.has(frm_doctype);
	}

	function add_static_activity_filter(args) {
		if (!args.filters) {
			args.filters = { is_system: 0 };
			return;
		}
		if (Array.isArray(args.filters)) {
			const exists = args.filters.some(
				(f) => Array.isArray(f) && f[1] === "is_system"
			);
			if (!exists) args.filters.push(["Activity", "is_system", "=", 0]);
		} else if (typeof args.filters === "object") {
			if (args.filters.is_system === undefined) args.filters.is_system = 0;
		}
	}

	// Scope-restricted Activity pickers: only the dynamic activities assigned
	// to the current top-bar company/branch may be offered — mirrors
	// session_context._activities_for_scope on the server.
	const _activity_names_cache = { key: "", names: null };

	function activity_scope_cache_key(scope) {
		return [
			scope?.company || "",
			scope?.branch || "",
			scope?.view_all_branches ? "all" : "one",
		].join("|");
	}

	function warm_activity_picker_cache(scope) {
		const s = scope || frappe.omnexa_core?.view_scope?.get?.() || {};
		const key = activity_scope_cache_key(s);
		if (_activity_names_cache.key === key && _activity_names_cache.names) return;
		frappe.call({
			method: "omnexa_core.omnexa_core.session_context.get_activities_for_branch",
			args: {
				branch: s.branch || null,
				company: s.company || null,
			},
			callback(r) {
				const rows = (r && r.message) || [];
				_activity_names_cache.key = key;
				_activity_names_cache.names = rows
					.map((x) => x && x.name)
					.filter(Boolean);
			},
		});
	}

	function scoped_activity_names() {
		const scope = frappe.omnexa_core?.view_scope?.get?.() || {};
		if (_activity_names_cache.key !== activity_scope_cache_key(scope)) {
			warm_activity_picker_cache(scope);
			return null; // cache stale — refetching, keep this search unscoped-by-name
		}
		return _activity_names_cache.names;
	}

	function add_scoped_activity_filter(args) {
		const names = scoped_activity_names();
		if (!names) return; // not loaded yet — is_system filter still applies
		const list = names.length ? names : ["__omnexa_no_activity__"];
		if (!args.filters) {
			args.filters = [["Activity", "name", "in", list]];
			return;
		}
		if (Array.isArray(args.filters)) {
			const exists = args.filters.some(
				(f) => Array.isArray(f) && f[1] === "name"
			);
			if (!exists) args.filters.push(["Activity", "name", "in", list]);
		} else if (typeof args.filters === "object") {
			if (args.filters.name === undefined) args.filters.name = ["in", list];
		}
	}

	// Activity-bound masters: Warehouse / GL Account / Cost Center / Item pickers
	// must offer only records tagged with the form's activity (plus untagged
	// shared masters, matching activity_coherence server rules).
	// Item is intentionally absent: items are shared masters selectable on
	// any transaction regardless of branch/activity (ORG_UNSCOPED_MASTERS).
	const ACTIVITY_SCOPED_MASTERS = new Set([
		"Warehouse",
		"GL Account",
		"Cost Center",
	]);

	function add_activity_scope_filter(args, activity) {
		const clause = ["activity", "in", [activity, ""]];
		if (!args.filters) {
			args.filters = [clause];
			return;
		}
		if (Array.isArray(args.filters)) {
			const exists = args.filters.some(
				(f) => Array.isArray(f) && f[0] === "activity"
			);
			if (!exists) args.filters.push(clause);
		} else if (typeof args.filters === "object") {
			// dict form cannot express OR — leave untouched, server still validates
		}
	}

	if (
		frappe.ui?.form?.ControlLink?.prototype &&
		!frappe.ui.form.ControlLink.prototype.__omnexa_activity_scope_patched
	) {
		const _control_link_proto = frappe.ui.form.ControlLink.prototype;
		_control_link_proto.__omnexa_activity_scope_patched = true;
		const _set_custom_query = _control_link_proto.set_custom_query;
		_control_link_proto.set_custom_query = function (args) {
			const out = _set_custom_query.apply(this, arguments);
			try {
				if (!this.df) return out;
				const doc_activity = this.frm && this.frm.doc ? this.frm.doc.activity : null;
				if (this.df.options === "Activity") {
					// static/system activities are never pickable — anywhere
					add_static_activity_filter(args);
					if (activity_picker_allowed(this.frm && this.frm.doctype)) {
						add_scoped_activity_filter(args);
					}
				} else if (
					doc_activity &&
					ACTIVITY_SCOPED_MASTERS.has(this.df.options)
				) {
					add_activity_scope_filter(args, doc_activity);
				}
			} catch (e) {
				/* ignore */
			}
			return out;
		};
	}

	activate_scope_body_class();
})();
