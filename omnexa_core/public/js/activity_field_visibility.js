/* global frappe */
// Activity-aware field/tab visibility: applies "Activity Field Visibility"
// rules for the activity selected in the navbar scope. No rules -> no-op.
(function () {
	"use strict";

	const API = "omnexa_core.omnexa_core.activity_field_rules.get_rules";
	const cache = {}; // doctype|activity -> {fieldname: action}
	let currentActivity = null;

	function activity() {
		try {
			return (frappe.omnexa_core?.view_scope?.get?.().activity) || "";
		} catch (e) {
			return "";
		}
	}

	function hide_control(control) {
		if (!control) return;
		try {
			control.df.hidden = 1;
			control.df.read_only = 1;
			if (control.$wrapper) control.$wrapper.hide();
			if (control.wrapper) control.wrapper.classList.add("hidden");
		} catch (e) { /* ignore */ }
	}

	function apply_rules(frm, rules) {
		if (!frm || !rules) return;
		Object.keys(rules).forEach((fn) => {
			const action = rules[fn];
			const is_tab = frm.meta && frm.meta.get_field(fn) &&
				frm.meta.get_field(fn).fieldtype === "Tab Break";
			if (action === "Hide") {
				if (is_tab) {
					const tab = (frm.layout?.tabs || []).find((t) => t.df && t.df.fieldname === fn);
					if (tab) {
						tab.df.hidden = 1;
						try { tab.toggle && tab.toggle(false); } catch (e) { /* ignore */ }
						if (tab.tab_link) tab.tab_link.hide();
						if (tab.wrapper) tab.wrapper.hide();
					} else {
						hide_field(frm, fn);
					}
				} else {
					hide_field(frm, fn);
				}
			} else if (action === "Read Only") {
				try { frm.set_df_property(fn, "read_only", 1); } catch (e) { /* ignore */ }
				const c = frm.fields_dict[fn];
				if (c && c.df) c.df.read_only = 1;
			}
		});
	}

	function hide_field(frm, fn) {
		try {
			frm.set_df_property(fn, "hidden", 1);
			frm.set_df_property(fn, "read_only", 1);
		} catch (e) { /* ignore */ }
		const c = frm.fields_dict[fn];
		if (c) {
			c.df.hidden = 1;
			c.df.read_only = 1;
			hide_control(c);
		}
	}

	function fetch_rules(frm, cb) {
		const act = activity();
		if (!act || !frm || !frm.doctype) { cb({}); return; }
		const key = `${frm.doctype}|${act}`;
		if (cache[key]) { cb(cache[key]); return; }
		frappe.call({
			method: API,
			args: { doctype: frm.doctype },
			callback(r) {
				const rules = (r && r.message) || {};
				cache[key] = rules;
				cb(rules);
			},
		});
	}

	function maybe_apply(frm) {
		if (!frm || frm.is_new && !frm.doc.name) { /* still apply on new */ }
		fetch_rules(frm, (rules) => {
			if (rules && Object.keys(rules).length) apply_rules(frm, rules);
		});
	}

	// Wrap Form.refresh so rules re-apply after every form render/refresh.
	const _refresh = frappe.ui.form.Form.prototype.refresh;
	frappe.ui.form.Form.prototype.refresh = function () {
		const ret = _refresh.apply(this, arguments);
		try { maybe_apply(this); } catch (e) { /* never break forms */ }
		return ret;
	};
})();
