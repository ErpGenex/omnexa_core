/* IAM Console — enterprise user management tabs.
 * Vanilla JS/jQuery, consistent with access-manager page conventions.
 * All data comes from whitelisted omnexa_core.omnexa_core.iam.api endpoints.
 */
frappe.pages["iam-console"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("IAM Console"),
		single_column: true,
	});

	const API = "omnexa_core.omnexa_core.iam.api";

	const TABS = [
		["users", __("Users")],
		["templates", __("Role Templates")],
		["roles", __("Roles & Permissions")],
		["designer", __("Permission Designer")],
		["apps", __("Application Access")],
		["data", __("Data Access")],
		["sessions", __("Sessions & Security")],
		["audit", __("Security Audit")],
		["reviews", __("Access Reviews")],
		["settings", __("IAM Settings")],
	];

	let activeTab = frappe.get_route()[2] || "users";
	if (!TABS.some((t) => t[0] === activeTab)) activeTab = "users";

	const $tabs = $(`<div class="iam-tabs" style="display:flex;flex-wrap:wrap;gap:4px;border-bottom:1px solid var(--border-color);margin-bottom:12px"></div>`);
	const $content = $(`<div class="iam-content"></div>`);
	$(page.body).append($tabs, $content);

	TABS.forEach(([key, label]) => {
		const $b = $(`<button class="btn btn-sm ${key === activeTab ? "btn-primary" : "btn-default"}" data-tab="${key}">${label}</button>`);
		$b.on("click", () => {
			activeTab = key;
			frappe.set_route("iam-console", key);
			renderTabs();
			render();
		});
		$tabs.append($b);
	});

	function renderTabs() {
		$tabs.find("button").each(function () {
			const k = $(this).data("tab");
			$(this).toggleClass("btn-primary", k === activeTab).toggleClass("btn-default", k !== activeTab);
		});
	}

	function esc(s) { return frappe.utils.escape_html(s == null ? "" : String(s)); }
	function call(method, args) {
		return frappe.call({ method: `${API}.${method}`, args: args || {}, freeze: true });
	}
	function table(cols, rows) {
		if (!rows || !rows.length) return `<div class="text-muted" style="padding:12px">${__("No records")}</div>`;
		return `<table class="table table-bordered" style="background:#fff"><thead><tr>${cols.map(c => `<th>${esc(c.label || c)}</th>`).join("")}</tr></thead><tbody>${rows.map(r =>
			`<tr>${cols.map(c => `<td>${typeof c === "object" ? (c.render ? c.render(r) : esc(r[c.key])) : esc(r[c])}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
	}
	function card(title, inner) {
		return `<div class="iam-card" style="background:#fff;border:1px solid var(--border-color);border-radius:8px;padding:12px;margin-bottom:12px"><div class="fw-bold mb-2">${esc(title)}</div>${inner}</div>`;
	}

	// ------------------------------------------------------------- Users tab
	function renderUsers() {
		const $c = $content.empty();
		$c.append(`<div class="d-flex mb-2" style="gap:8px">
			<input class="form-control" id="iam-user-search" placeholder="${__("Search name / email / user id…")}" style="max-width:340px">
			<select class="form-control" id="iam-user-status" style="max-width:160px">
				<option value="">${__("All statuses")}</option><option>Active</option><option>Suspended</option><option>Disabled</option>
			</select>
			<button class="btn btn-primary btn-sm" id="iam-user-go">${__("Search")}</button>
		</div><div id="iam-user-table"></div>`);

		function load() {
			call("iam_user_list", {
				search: $("#iam-user-search").val(),
				status: $("#iam-user-status").val(),
				limit_page_length: 100,
			}).then((r) => {
				const rows = (r.message.users || []).map(u => ({
					...u,
					_actions: `<button class="btn btn-xs btn-default iam-act" data-act="form" data-user="${esc(u.name)}">${__("Edit")}</button>
						<button class="btn btn-xs btn-warning iam-act" data-act="suspend" data-user="${esc(u.name)}">${__("Suspend")}</button>
						<button class="btn btn-xs btn-success iam-act" data-act="activate" data-user="${esc(u.name)}">${__("Activate")}</button>
						<button class="btn btn-xs btn-danger iam-act" data-act="revoke" data-user="${esc(u.name)}">${__("Revoke Sessions")}</button>
						<button class="btn btn-xs btn-default iam-act" data-act="history" data-user="${esc(u.name)}">${__("History")}</button>`,
				}));
				$("#iam-user-table").html(table([
					{ key: "name", label: __("User") }, { key: "full_name", label: __("Name") },
					{ key: "email", label: __("Email") }, { key: "user_type", label: __("Type") },
					{ key: "iam_status", label: __("IAM Status") },
					{ key: "last_login", label: __("Last Login") },
					{ key: "roles", label: __("Roles"), render: u => (u.roles || []).map(esc).join(", ") },
					{ key: "_actions", label: __("Actions"), render: u => u._actions },
				], rows));
			});
		}
		$("#iam-user-go").on("click", load);
		$("#iam-user-search").on("keydown", e => { if (e.key === "Enter") load(); });
		$c.on("click", ".iam-act", function () {
			const act = $(this).data("act"), user = $(this).data("user");
			if (act === "form") { frappe.set_route("Form", "User", user); return; }
			if (act === "history") {
				call("iam_security_events", { user, limit_page_length: 50 }).then(r => {
					frappe.msgprint({ title: __("Security History — ") + user, message: table([
						{ key: "event_time", label: __("Time") }, { key: "event_type", label: __("Event") },
						{ key: "result", label: __("Result") }, { key: "reason", label: __("Reason") },
					], r.message.events || []) });
				});
				return;
			}
			const map = { suspend: "Suspended", activate: "Active", revoke: null };
			if (act === "revoke") {
				call("iam_revoke_sessions", { user }).then(() => frappe.show_alert({ message: __("Sessions revoked"), indicator: "green" }));
			} else {
				call("iam_set_user_status", { user, status: map[act] }).then(() => { frappe.show_alert({ message: __("Status updated"), indicator: "green" }); load(); });
			}
		});
		load();
	}

	// -------------------------------------------------------- Templates tab
	function renderTemplates() {
		const $c = $content.empty();
		$c.append(`<div class="d-flex mb-2" style="gap:8px">
			<select class="form-control" id="iam-tpl-cat" style="max-width:260px">
				<option value="">${__("All categories")}</option>
			</select>
			<input class="form-control" id="iam-tpl-users" placeholder="${__("Apply to users (comma separated emails)")}" style="max-width:340px">
			<button class="btn btn-primary btn-sm" id="iam-tpl-apply">${__("Apply Template")}</button>
		</div><div id="iam-tpl-list"></div>`);

		function load() {
			call("iam_role_templates", { category: $("#iam-tpl-cat").val() || null }).then(r => {
				const tpls = r.message.templates || [];
				const cats = [...new Set(tpls.map(t => t.category).filter(Boolean))];
				const $sel = $("#iam-tpl-cat");
				if ($sel.find("option").length <= 1) cats.forEach(c => $sel.append(`<option>${esc(c)}</option>`));
				$("#iam-tpl-list").html(tpls.map(t => card(esc(t.title), `
					<div class="small text-muted">${esc(t.template_code)} · v${t.version} · ${esc(t.category || "")}</div>
					<div class="small">${esc(t.description || "")}</div>
					<div>${(t.roles || []).map(r => `<span class="badge badge-primary">${esc(r)}</span>`).join(" ")}</div>
					<button class="btn btn-xs btn-default mt-2 iam-tpl-pick" data-code="${esc(t.template_code)}">${__("Select for apply")}</button>
				`)).join(""));
				$("#iam-tpl-list .iam-tpl-pick").data("picked", null);
			});
		}
		let picked = null;
		$c.on("click", ".iam-tpl-pick", function () {
			picked = $(this).data("code");
			$(".iam-tpl-pick").removeClass("btn-primary").addClass("btn-default");
			$(this).addClass("btn-primary").removeClass("btn-default");
		});
		$("#iam-tpl-apply").on("click", () => {
			const users = $("#iam-tpl-users").val();
			if (!picked || !users) { frappe.msgprint(__("Select a template and enter users.")); return; }
			call("iam_apply_template", { template_code: picked, users }).then(r => {
				frappe.msgprint({ title: __("Apply Result"), message: table([
					{ key: "user", label: __("User") }, { key: "ok", label: __("OK") }, { key: "error", label: __("Error") },
				], (r.message.results || []).map(x => ({ user: x.user, ok: x.ok ? "✓" : "✗", error: x.error || "" }))) });
			});
		});
		$("#iam-tpl-cat").on("change", load);
		load();
	}

	// ------------------------------------------------ Roles & Permissions
	function renderRoles() {
		const $c = $content.empty();
		$c.append(`<div class="row"><div class="col-md-5"><div class="fw-bold mb-2">${__("Roles")}</div><div id="iam-role-list"></div></div>
			<div class="col-md-7"><div class="fw-bold mb-2">${__("DocType Permissions")}</div>
			<input class="form-control mb-2" id="iam-role-dt" placeholder="${__("DocType name…")}">
			<button class="btn btn-sm btn-default mb-2" id="iam-role-load">${__("Load Permissions")}</button>
			<div id="iam-role-perms"></div></div></div>`);
		frappe.call({ method: "frappe.client.get_list", args: { doctype: "Role", fields: ["name", "role_name", "desk_access"], limit_page_length: 300, order_by: "name" } })
			.then(r => {
				$("#iam-role-list").html(table([
					{ key: "name", label: __("Role") }, { key: "desk_access", label: __("Desk") },
					{ key: "_pick", label: "", render: x => `<button class="btn btn-xs btn-default iam-pick-role" data-role="${esc(x.name)}">${__("Inspect")}</button>` },
				], r.message || []));
			});
		$c.on("click", ".iam-pick-role", function () {
			const role = $(this).data("role");
			const dt = $("#iam-role-dt").val();
			if (!dt) { frappe.msgprint(__("Enter a DocType name first.")); return; }
			frappe.call({ method: "frappe.client.get_list", args: { doctype: "DocPerm", filters: { parent: dt, role }, fields: ["name", "read", "write", "create", "delete", "submit", "cancel", "amend", "print", "export", "import", "share", "report", "permlevel"], limit_page_length: 10 } })
				.then(rr => {
					$("#iam-role-perms").html(card(dt + " — " + role, table([
						{ key: "permlevel", label: __("Lvl") }, { key: "read", label: "R" }, { key: "write", label: "W" },
						{ key: "create", label: "C" }, { key: "delete", label: "D" }, { key: "submit", label: "S" },
						{ key: "cancel", label: "X" }, { key: "amend", label: "A" }, { key: "print", label: "P" },
						{ key: "export", label: "E" }, { key: "report", label: "Rep" },
					], rr.message || [])));
				});
		});
	}

	// ---------------------------------------------------- Permission Designer
	function renderDesigner() {
		const $c = $content.empty();
		$c.append(`<div class="row">
			<div class="col-md-4"><div class="fw-bold mb-2">${__("1. Application / DocType")}</div>
				<input class="form-control mb-2" id="iam-ds-dt" placeholder="${__("DocType (e.g. Sales Invoice)")}">
				<button class="btn btn-sm btn-default" id="iam-ds-fields">${__("Load Fields")}</button>
				<div id="iam-ds-fields-out" class="mt-2"></div></div>
			<div class="col-md-4"><div class="fw-bold mb-2">${__("2. Field Policies")}</div>
				<div id="iam-ds-policies"></div>
				<hr><div class="small fw-bold">${__("New policy")}</div>
				<div class="form-group"><label>${__("Field")}</label><input class="form-control" id="iam-ds-field"></div>
				<div class="form-group"><label>${__("Role or User")}</label><input class="form-control" id="iam-ds-target" placeholder="${__("role:Sales Manager or user:email")}"></div>
				<div class="form-group"><label>${__("Action")}</label><select class="form-control" id="iam-ds-action"><option>Hide</option><option>Read</option><option>Write</option><option>Export</option><option>Print</option></select></div>
				<button class="btn btn-sm btn-primary" id="iam-ds-save">${__("Save Policy")}</button></div>
			<div class="col-md-4"><div class="fw-bold mb-2">${__("3. Preview as User")}</div>
				<input class="form-control mb-2" id="iam-ds-user" placeholder="${__("user email")}">
				<button class="btn btn-sm btn-default" id="iam-ds-sim">${__("Simulate Read")}</button>
				<div id="iam-ds-sim-out" class="mt-2"></div></div>
		</div>`);

		$("#iam-ds-fields").on("click", () => {
			const dt = $("#iam-ds-dt").val();
			if (!dt) return;
			call("iam_doctype_fields", { doctype: dt }).then(r => {
				$("#iam-ds-fields-out").html((r.message.fields || []).map(f =>
					`<div class="small"><code>${esc(f.fieldname)}</code> — ${esc(f.label)} <span class="text-muted">(${f.fieldtype}${f.permlevel ? ", permlevel " + f.permlevel : ""})</span></div>`).join(""));
			});
			call("iam_field_policies", { target_doctype: dt }).then(r => {
				$("#iam-ds-policies").html(table([
					{ key: "fieldname", label: __("Field") }, { key: "role", label: __("Role") },
					{ key: "user", label: __("User") }, { key: "action", label: __("Action") },
					{ key: "is_active", label: __("Active") },
				], r.message.policies || []));
			});
		});
		$("#iam-ds-save").on("click", () => {
			const dt = $("#iam-ds-dt").val(), field = $("#iam-ds-field").val(),
				target = $("#iam-ds-target").val(), action = $("#iam-ds-action").val();
			if (!dt || !field || !target) { frappe.msgprint(__("DocType, field and target are required.")); return; }
			const isRole = target.startsWith("role:");
			const args = {
				doctype: "IAM Field Policy",
				fieldname_map: {
					policy_name: `${dt}.${field}.${action}`,
					target_doctype: dt, fieldname: field, action: action,
					is_active: 1, reason: "Created from IAM Console",
					role: isRole ? target.slice(5) : null,
					user: isRole ? null : (target.startsWith("user:") ? target.slice(5) : target),
				},
			};
			frappe.call({ method: "frappe.client.insert", args }).then(() => {
				frappe.show_alert({ message: __("Policy saved"), indicator: "green" });
				$("#iam-ds-fields").click();
			});
		});
		$("#iam-ds-sim").on("click", () => {
			const dt = $("#iam-ds-dt").val(), user = $("#iam-ds-user").val();
			if (!dt || !user) return;
			call("iam_simulate_user", { user, doctype: dt, ptype: "read" }).then(r => {
				$("#iam-ds-sim-out").html(`<pre class="small">${esc(JSON.stringify(r.message, null, 2))}</pre>`);
			});
		});
	}

	// -------------------------------------------------------- Application Access
	function renderApps() {
		const $c = $content.empty();
		$c.append(`<div class="d-flex mb-2"><button class="btn btn-sm btn-default" id="iam-apps-sync">${__("Sync Installed Apps")}</button></div><div id="iam-apps-list"></div>`);
		function load() {
			call("iam_applications").then(r => {
				$("#iam-apps-list").html(table([
					{ key: "app_name", label: __("App") }, { key: "title", label: __("Title") },
					{ key: "module", label: __("Module") }, { key: "category", label: __("Category") },
					{ key: "is_active", label: __("Active") },
				], r.message.applications || []));
			});
		}
		$("#iam-apps-sync").on("click", () => call("iam_applications", { sync: true }).then(load));
		load();
	}

	// ------------------------------------------------------------- Data Access
	function renderData() {
		const $c = $content.empty();
		$c.append(card($("Data Scope Summary"), `
			<div class="small text-muted">${__("Data isolation is enforced server-side by the existing branch/company/activity permission query layer plus IAM Access Exceptions. Configure per-user scope via User Branch Access and Company/Branch/Activity links.")}</div>
			<button class="btn btn-sm btn-default mt-2" id="iam-data-uba">${__("Open User Branch Access")}</button>`));
		$("#iam-data-uba").on("click", () => frappe.set_route("List", "User Branch Access"));
	}

	// ------------------------------------------------------ Sessions & Security
	function renderSessions() {
		const $c = $content.empty();
		$c.append(`<div id="iam-sess-stats" class="row mb-3"></div><div id="iam-sess-table"></div>`);
		call("iam_dashboard").then(r => {
			const d = r.message;
			$("#iam-sess-stats").html([
				[__("Active Sessions"), d.active_sessions], [__("Failed Logins"), d.failed_logins],
				[__("Suspended Users"), d.suspended_users], [__("Permission Changes"), d.permission_changes],
			].map(([l, v]) => `<div class="col-md-3"><div class="iam-stat" style="background:#fff;border:1px solid var(--border-color);border-radius:8px;padding:12px;text-align:center"><div class="h4 mb-0">${v}</div><div class="small text-muted">${l}</div></div></div>`).join(""));
		});
		call("iam_list_sessions").then(r => {
			$("#iam-sess-table").html(table([
				{ key: "user", label: __("User") }, { key: "sid", label: __("Session") },
				{ key: "ipaddress", label: __("IP") }, { key: "lastupdate", label: __("Last Activity") },
				{ key: "status", label: __("Status") },
			], (r.message.sessions || []).slice(0, 200)));
		});
	}

	// ------------------------------------------------------------ Security Audit
	function renderAudit() {
		const $c = $content.empty();
		$c.append(`<div class="d-flex mb-2" style="gap:8px">
			<select class="form-control" id="iam-audit-type" style="max-width:240px"><option value="">${__("All events")}</option></select>
			<input class="form-control" id="iam-audit-user" placeholder="${__("User")}" style="max-width:220px">
			<button class="btn btn-sm btn-default" id="iam-audit-go">${__("Filter")}</button></div>
		<div id="iam-audit-table"></div>`);
		const types = ["Login", "Logout", "Login Failed", "Suspended", "Reactivated", "Session Revoked",
			"Password Reset", "Role Assigned", "Role Removed", "Permission Changed", "Access Denied",
			"Privilege Escalation Attempt", "Data Export", "Other"];
		types.forEach(t => $("#iam-audit-type").append(`<option>${t}</option>`));
		function load() {
			call("iam_security_events", {
				event_type: $("#iam-audit-type").val() || null,
				user: $("#iam-audit-user").val() || null,
				limit_page_length: 200,
			}).then(r => {
				$("#iam-audit-table").html(table([
					{ key: "event_time", label: __("Time") }, { key: "event_type", label: __("Event") },
					{ key: "user", label: __("User") }, { key: "actor", label: __("Actor") },
					{ key: "target_doctype", label: __("Target") }, { key: "result", label: __("Result") },
					{ key: "ip_address", label: __("IP") }, { key: "reason", label: __("Reason") },
				], r.message.events || []));
			});
		}
		$("#iam-audit-go").on("click", load);
		load();
	}

	// ---------------------------------------------------------- Access Reviews
	function renderReviews() {
		const $c = $content.empty();
		$c.append(`<div class="d-flex mb-2" style="gap:8px">
			<input class="form-control" id="iam-rev-name" placeholder="${__("Review name")}" style="max-width:240px">
			<input class="form-control" id="iam-rev-from" type="date" style="max-width:160px">
			<input class="form-control" id="iam-rev-to" type="date" style="max-width:160px">
			<button class="btn btn-primary btn-sm" id="iam-rev-create">${__("Start Review")}</button></div>
		<div id="iam-rev-list"></div>`);
		function load() {
			call("iam_access_reviews").then(r => {
				$("#iam-rev-list").html(table([
					{ key: "review_name", label: __("Review") }, { key: "period_from", label: __("From") },
					{ key: "period_to", label: __("To") }, { key: "status", label: __("Status") },
					{ key: "reviewer", label: __("Reviewer") }, { key: "completed_at", label: __("Completed") },
				], r.message.reviews || []));
			});
		}
		$("#iam-rev-create").on("click", () => {
			call("iam_start_access_review", {
				review_name: $("#iam-rev-name").val() || __("Access Review"),
				period_from: $("#iam-rev-from").val(), period_to: $("#iam-rev-to").val(),
			}).then(() => load());
		});
		load();
	}

	// -------------------------------------------------------------- Settings
	function renderSettings() {
		const $c = $content.empty();
		$c.append(`<div id="iam-settings"></div>`);
		call("iam_settings").then(r => {
			const s = r.message.settings || {};
			$("#iam-settings").html(card($("IAM Settings"), `
				<div class="form-group"><label>${__("Require MFA (policy flag)")}</label>
					<select class="form-control" id="iam-set-mfa" style="max-width:200px"><option value="0" ${s.iam_require_mfa != "1" ? "selected" : ""}>${__("No")}</option><option value="1" ${s.iam_require_mfa == "1" ? "selected" : ""}>${__("Yes")}</option></select></div>
				<div class="form-group"><label>${__("Session timeout (hours)")}</label>
					<input class="form-control" id="iam-set-timeout" type="number" value="${esc(s.iam_session_timeout_hours || "")}" style="max-width:200px"></div>
				<div class="form-group"><label>${__("Max concurrent sessions")}</label>
					<input class="form-control" id="iam-set-maxsess" type="number" value="${esc(s.iam_max_sessions || "")}" style="max-width:200px"></div>
				<button class="btn btn-primary btn-sm" id="iam-set-save">${__("Save")}</button>`));
			$("#iam-set-save").on("click", () => {
				[["iam_require_mfa", "#iam-set-mfa"], ["iam_session_timeout_hours", "#iam-set-timeout"], ["iam_max_sessions", "#iam-set-maxsess"]]
					.forEach(([k, sel]) => call("iam_set_setting", { key: k, value: $(sel).val() }));
				frappe.show_alert({ message: __("Settings saved"), indicator: "green" });
			});
		});
	}

	const RENDER = { users: renderUsers, templates: renderTemplates, roles: renderRoles,
		designer: renderDesigner, apps: renderApps, data: renderData,
		sessions: renderSessions, audit: renderAudit, reviews: renderReviews, settings: renderSettings };

	function render() { (RENDER[activeTab] || renderUsers)(); }
	render();
};
