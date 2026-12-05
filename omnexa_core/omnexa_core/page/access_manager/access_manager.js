frappe.pages["access-manager"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Access Manager"),
		single_column: true,
	});

	const API = "omnexa_core.omnexa_core.access_mgmt.api";
	let templates = [];
	let users = [];

	const templateColor = {};
	const roleColor = {};

	const $body = $(`
		<div class="access-manager">
			<div class="row">
				<div class="col-md-4">
					<div class="mb-2 fw-bold">${__("Role Templates")}</div>
					<div class="text-muted small mb-2">${__("Drag a template onto a user card to apply it.")}</div>
					<div data-field="palette"></div>
				</div>
				<div class="col-md-8">
					<div class="d-flex mb-2">
						<input class="form-control" data-field="user-search" placeholder="${__("Search users…")}" style="max-width:320px">
						<button class="btn btn-default ms-2" data-action="simulate-selected">${__("Simulate Selected")}</button>
					</div>
					<div data-field="users" style="display:flex;flex-wrap:wrap;gap:10px"></div>
				</div>
			</div>
		</div>
	`);
	$(page.body).append($body);

	function renderPalette() {
		const $p = $body.find('[data-field="palette"]').empty();
		templates.forEach((t) => {
			const $chip = $(`
				<div class="am-template" draggable="true" data-code="${t.template_code}"
					style="border-right:6px solid ${t.color};padding:8px 12px;margin-bottom:8px;border-radius:6px;background:#fff;cursor:grab">
					<div class="fw-bold">${frappe.utils.escape_html(t.title)}</div>
					<div class="small text-muted">${t.title_ar || ""}</div>
					<div class="small">${(t.roles || []).map((r) => `<span class="badge" style="background:${t.color}">${frappe.utils.escape_html(r)}</span>`).join(" ")}</div>
				</div>`);
			$chip.on("dragstart", (e) => {
				e.originalEvent.dataTransfer.setData("text/template", t.template_code);
			});
			$p.append($chip);
		});
	}

	function renderUsers(filter) {
		const $u = $body.find('[data-field="users"]').empty();
		users
			.filter((u) => !filter || (u.name + " " + (u.full_name || "")).toLowerCase().includes(filter.toLowerCase()))
			.forEach((u) => {
				const chips = (u.roles || [])
					.map((r) => {
						const color = roleColor[r] || "#6b7280";
						return `<span class="badge am-role" data-user="${u.name}" data-role="${r}" style="background:${color};cursor:pointer" title="${__("Click to revoke")}">${frappe.utils.escape_html(r)}</span>`;
					})
					.join(" ");
				const $card = $(`
					<div class="am-user card" data-user="${u.name}" style="width:260px">
						<div class="card-body p-2">
							<div class="fw-bold small">${frappe.utils.escape_html(u.full_name || u.name)}</div>
							<div class="small text-muted">${u.name}</div>
							<div class="mt-1" style="line-height:1.8">${chips || '<span class="text-muted small">—</span>'}</div>
						</div>
					</div>`);
				$card.on("dragover", (e) => {
					e.preventDefault();
					e.originalEvent.dataTransfer.dropEffect = "copy";
				});
				$card.on("drop", (e) => {
					e.preventDefault();
					const code = e.originalEvent.dataTransfer.getData("text/template");
					if (code) applyTemplate(u.name, code);
				});
				$u.append($card);
			});
		// revoke on chip click
		$u.find(".am-role").on("click", function () {
			const user = $(this).data("user");
			const role = $(this).data("role");
			frappe.confirm(
				__("Revoke role {0} from {1}?", [role, user]),
					() => {
						frappe.call({
							method: `${API}.set_user_roles`,
							args: { username: user, roles: role, mode: "remove" },
							callback: () => reload(),
						});
					}
			);
		});
	}

	function applyTemplate(username, code) {
		frappe.call({
			method: `${API}.apply_role_template`,
			args: { username, template_code: code, mode: "add" },
			freeze: true,
			freeze_message: __("Applying template…"),
			callback: () => {
				frappe.show_alert({ message: __("Template applied"), indicator: "green" });
				reload();
			},
		});
	}

	function reload() {
		Promise.all([
			frappe.call({ method: `${API}.list_role_templates`, freeze: false }),
			frappe.call({ method: `${API}.list_users`, args: { limit: 200 }, freeze: false }),
		]).then(([tRes, uRes]) => {
			templates = tRes.message || [];
			users = uRes.message || [];
			templates.forEach((t) => {
				(t.roles || []).forEach((r) => (roleColor[r] = t.color));
			});
			renderPalette();
			renderUsers($body.find('[data-field="user-search"]').val());
		});
	}

	$body.find('[data-field="user-search"]').on("input", function () {
		renderUsers(this.value);
	});
	$body.find('[data-action="simulate-selected"]').on("click", function () {
		const user = prompt(__("Username to simulate:"), frappe.session.user);
		if (!user) return;
		frappe.call({
			method: `${API}.simulate`,
			args: { username: user },
			freeze: true,
			callback: (r) => {
				const d = r.message;
				frappe.msgprint({
					title: __("Access Simulation — {0}", [user]),
					message: `
						<p><b>${__("Roles:")}</b> ${d.roles.join(", ")}</p>
						<p><b>${__("Readable DocTypes:")}</b> ${d.doctypes_readable.length}</p>
						<p><b>${__("Visible Workspaces:")}</b> ${d.workspaces.length}</p>
						${(d.sod_warnings || []).map((w) => `<p class="text-danger">⚠ ${w}</p>`).join("")}
					`,
				});
			},
		});
	});

	reload();
};
