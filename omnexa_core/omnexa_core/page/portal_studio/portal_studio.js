/* Portal Studio — visual admin for the unified portal registry.
 * Lists portals, allows create/edit basics, role bindings, publish,
 * version history and rollback. Composition of existing components only;
 * new backend logic still requires development (see 03_ARCHITECTURE).
 */
frappe.pages["portal-studio"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Portal Studio"), single_column: true });
	page.main.addClass("portal-studio");
	const API = "omnexa_core.omnexa_core.portal_api";

	const $bar = $(`
		<div class="d-flex mb-3" style="gap:8px;flex-wrap:wrap">
			<button class="btn btn-primary btn-sm" data-a="new">${__("New Portal")}</button>
			<button class="btn btn-default btn-sm" data-a="reload">${__("Refresh")}</button>
			<span class="text-muted small" data-f="count"></span>
		</div>
		<div data-f="list"></div>
		<div data-f="editor" style="display:none"></div>`).appendTo(page.main);

	function load() {
		frappe.call({ method: API + ".admin_list_portals", callback: (r) => {
			const rows = r.message || [];
			$bar.find('[data-f="count"]').text(`${rows.length} portal(s)`);
			const $list = $bar.find('[data-f="list"]').empty();
			if (!rows.length) { $list.html(`<div class="text-muted">${__("No portals yet.")}</div>`); return; }
			rows.forEach((p) => {
				const badge = p.status === "Published" ? "badge-success" : p.status === "Disabled" ? "badge-danger" : "badge-secondary";
				$list.append(`<div class="portal-row d-flex align-items-center" style="gap:10px;padding:10px;border:1px solid #E2E6EF;border-radius:8px;margin-bottom:8px;background:#fff">
					<div style="flex:1;min-width:0">
						<div style="font-weight:600">${frappe.utils.escape_html(p.title)} <span class="text-muted small">${frappe.utils.escape_html(p.portal_id)}</span></div>
						<div class="text-muted small">${frappe.utils.escape_html(p.app || "")} · ${frappe.utils.escape_html(p.portal_type || "")} · ${frappe.utils.escape_html(p.engine || "")} · v${p.version || 0}</div>
					</div>
					<span class="badge ${badge}">${frappe.utils.escape_html(p.status)}</span>
					<button class="btn btn-default btn-xs" data-a="edit" data-p="${p.name}">${__("Edit")}</button>
					<button class="btn btn-default btn-xs" data-a="access" data-p="${p.name}">${__("Access")}</button>
					<button class="btn btn-default btn-xs" data-a="versions" data-p="${p.name}">${__("Versions")}</button>
					${p.status !== "Published" ? `<button class="btn btn-primary btn-xs" data-a="publish" data-p="${p.name}">${__("Publish")}</button>` : ""}
				</div>`);
			});
		}});
	}

	function openEditor(name) {
		const $ed = $bar.find('[data-f="editor"]').show().empty();
		$bar.find('[data-f="list"]').hide();
		const isNew = !name;
		const fields = [
			{ fieldtype: "Data", fieldname: "portal_id", label: "Portal ID", reqd: 1, read_only: !isNew },
			{ fieldtype: "Data", fieldname: "title", label: "Title", reqd: 1 },
			{ fieldtype: "Data", fieldname: "title_ar", label: "Title (AR)" },
			{ fieldtype: "Data", fieldname: "app", label: "App slug", reqd: 1 },
			{ fieldtype: "Select", fieldname: "portal_type", label: "Type", options: "Customer\nSupplier\nEmployee\nDoctor\nPatient\nStudent\nPartner\nInvestor\nPublic\nCustom", reqd: 1, default: "Custom" },
			{ fieldtype: "Select", fieldname: "engine", label: "Engine", options: "Desk Page\nPublic Shell\nMulti-Portal\nCustom", reqd: 1, default: "Desk Page" },
			{ fieldtype: "Data", fieldname: "route", label: "Route" },
			{ fieldtype: "Code", fieldname: "config", label: "Config (JSON)", options: "JSON" },
			{ fieldtype: "Text", fieldname: "description", label: "Description" },
		];
		const dlg = new frappe.ui.Dialog({
			title: isNew ? __("New Portal") : __("Edit Portal"), fields,
			primary_action_label: __("Save"),
			primary_action(values) {
				frappe.call({
					method: "frappe.client.save",
					args: isNew
						? { doc: JSON.stringify({ doctype: "Portal", ...values }) }
						: { doc: JSON.stringify({ doctype: "Portal", name, ...values }) },
					callback: () => { dlg.hide(); load(); },
				});
			},
		});
		if (!isNew) {
			frappe.db.get_doc("Portal", name).then((d) => { dlg.set_value(d); dlg.show(); });
		} else dlg.show();
	}

	function accessPanel(portal) {
		frappe.call({ method: API + ".admin_list_access", args: { portal }, callback: (r) => {
			const rows = r.message || [];
			let html = `<div style="max-height:50vh;overflow:auto"><table class="table table-sm"><thead><tr><th>Role</th><th>User</th><th>Default</th><th></th></tr></thead><tbody>`;
			rows.forEach((a) => {
				html += `<tr><td>${frappe.utils.escape_html(a.role || "—")}</td><td>${frappe.utils.escape_html(a.user || "—")}</td><td>${a.is_default ? "★" : ""}</td><td><button class="btn btn-xs btn-danger" data-del="${a.name}">${__("Del")}</button></td></tr>`;
			});
			html += `</tbody></table></div>
			<div class="d-flex" style="gap:6px;margin-top:8px">
				<input class="form-control input-sm" data-f="role" placeholder="${__("Role name")}" style="width:180px">
				<input class="form-control input-sm" data-f="user" placeholder="${__("or User email")}" style="width:200px">
				<label class="small"><input type="checkbox" data-f="def"> ${__("default")}</label>
				<button class="btn btn-primary btn-xs" data-a="bind">${__("Bind")}</button>
			</div>`;
			const dlg = new frappe.ui.Dialog({ title: __("Portal Access — {0}").format(portal), size: "large" });
			dlg.$body.html(html);
			dlg.$body.find("[data-del]").on("click", function () {
				frappe.call({ method: "frappe.client.delete", args: { doctype: "Portal Access", name: $(this).data("del") }, callback: () => accessPanel(portal) });
			});
			dlg.$body.find("[data-a='bind']").on("click", function () {
				frappe.call({
					method: API + ".admin_set_access",
					args: { portal, role: dlg.$body.find("[data-f='role']").val() || null, user: dlg.$body.find("[data-f='user']").val() || null, is_default: dlg.$body.find("[data-f='def']").is(":checked") ? 1 : 0 },
					callback: () => accessPanel(portal),
				});
			});
			dlg.show();
		}});
	}

	function versionsPanel(portal) {
		frappe.call({ method: API + ".admin_versions", args: { portal }, callback: (r) => {
			const rows = r.message || [];
			let html = `<table class="table table-sm"><thead><tr><th>v</th><th>Status</th><th>By</th><th>At</th><th>Notes</th><th></th></tr></thead><tbody>`;
			rows.forEach((v) => {
				html += `<tr><td>${v.version}</td><td>${v.status}</td><td>${frappe.utils.escape_html(v.published_by || "")}</td><td>${frappe.utils.escape_html(v.published_at || "")}</td><td>${frappe.utils.escape_html(v.release_notes || "")}</td>
				<td><button class="btn btn-xs btn-default" data-rb="${v.version}">${__("Rollback")}</button></td></tr>`;
			});
			html += `</tbody></table>`;
			const dlg = new frappe.ui.Dialog({ title: __("Versions — {0}").format(portal), size: "large" });
			dlg.$body.html(html || "<div class='text-muted'>No versions.</div>");
			dlg.$body.find("[data-rb]").on("click", function () {
				frappe.confirm(__("Restore config from v{0}? Portal returns to Draft.").format($(this).data("rb")), () => {
					frappe.call({ method: API + ".admin_rollback", args: { portal, version: $(this).data("rb") }, callback: () => { dlg.hide(); load(); } });
				});
			});
			dlg.show();
		}});
	}

	$bar.on("click", "[data-a='reload']", load);
	$bar.on("click", "[data-a='new']", () => openEditor(null));
	$bar.on("click", "[data-a='edit']", function () { openEditor($(this).data("p")); });
	$bar.on("click", "[data-a='access']", function () { accessPanel($(this).data("p")); });
	$bar.on("click", "[data-a='versions']", function () { versionsPanel($(this).data("p")); });
	$bar.on("click", "[data-a='publish']", function () {
		frappe.prompt(__("Release notes (optional)"), (notes) => {
			frappe.call({ method: API + ".admin_publish", args: { portal: $(this).data("p"), release_notes: notes }, callback: load });
		});
	});
	load();
};
