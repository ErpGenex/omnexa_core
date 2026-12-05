frappe.pages["dashboard-designer"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Dashboard Designer"),
		single_column: true,
	});

	const API = "omnexa_core.omnexa_core.access_mgmt.api";

	const $body = $(`
		<div class="dashboard-designer">
			<div class="row mb-3">
				<div class="col-md-4" data-field="dashboard"></div>
				<div class="col-md-4" data-field="preview-user"></div>
				<div class="col-md-4 d-flex align-items-end">
					<button class="btn btn-primary w-100" data-action="preview">${__("Preview as User")}</button>
					<button class="btn btn-default ms-2" data-action="edit">${__("Open in Desk")}</button>
				</div>
			</div>
			<div data-field="widgets"></div>
			<div data-field="preview" class="mt-4"></div>
		</div>
	`);
	$(page.body).append($body);

	let currentDashboard = null;

	const dashField = frappe.ui.form.make_control({
		parent: $body.find('[data-field="dashboard"]'),
		df: {
			fieldname: "dashboard",
			label: __("Dynamic Dashboard"),
			fieldtype: "Link",
			options: "Dynamic Dashboard",
			change: () => {
				currentDashboard = dashField.get_value();
				loadWidgets();
			},
		},
		render_input: true,
	});

	const userField = frappe.ui.form.make_control({
		parent: $body.find('[data-field="preview-user"]'),
		df: {
			fieldname: "preview_user",
			label: __("Preview as User"),
			fieldtype: "Link",
			options: "User",
			default: frappe.session.user,
		},
		render_input: true,
	});

	function loadWidgets() {
		const $w = $body.find('[data-field="widgets"]').empty();
		if (!currentDashboard) return;
		frappe.call({
			method: "frappe.client.get",
			args: { doctype: "Dynamic Dashboard", name: currentDashboard },
			callback: (r) => {
				const widgets = (r.message && r.message.widgets) || [];
				if (!widgets.length) {
					$w.html('<p class="text-muted">' + __("No widgets yet — open the dashboard in Desk to add rows.") + "</p>");
					return;
				}
				const $table = $(`<table class="table table-sm table-bordered"><thead><tr>
					<th>#</th><th>${__("Type")}</th><th>${__("Title")}</th><th>${__("DocType")}</th><th>${__("Group By")}</th><th>${__("Aggregate")}</th><th>${__("Color")}</th>
				</tr></thead><tbody></tbody></table>`);
				widgets.forEach((w, i) => {
					$table.find("tbody").append(`<tr>
						<td>${i + 1}</td><td>${frappe.utils.escape_html(w.widget_type || "")}</td>
						<td>${frappe.utils.escape_html(w.title || "")}</td>
						<td>${frappe.utils.escape_html(w.target_doctype || "")}</td>
						<td>${frappe.utils.escape_html(w.group_by || "")}</td>
						<td>${frappe.utils.escape_html(w.aggregate || "")}</td>
						<td><span style="display:inline-block;width:14px;height:14px;border-radius:3px;background:${w.color || "#999"}"></span></td>
					</tr>`);
				});
				$w.append($table);
			},
		});
	}

	function renderPreview(data) {
		const $p = $body.find('[data-field="preview"]').empty();
		$p.append(`<h5>${__("Preview")} — ${frappe.utils.escape_html(data.dashboard || "")}</h5>`);
		if (data.kpis.length) {
			const $row = $('<div class="row mb-3"></div>');
			data.kpis.forEach((k) => {
				$row.append(`<div class="col-md-3"><div class="card"><div class="card-body">
					<div class="small text-muted">${frappe.utils.escape_html(k.title_ar || k.title || "")}</div>
					<div class="h4" style="color:${k.color || "#2563eb"}">${frappe.utils.fmt_money ? frappe.utils.fmt_money(k.value) : k.value}</div>
				</div></div></div>`);
			});
			$p.append($row);
		}
		data.charts.forEach((c) => {
			const $card = $(`<div class="card mb-3"><div class="card-body"><h6>${frappe.utils.escape_html(c.title_ar || c.title || "")}</h6><div class="dd-chart" style="height:220px"></div></div></div>`);
			$p.append($card);
			try {
				new frappe.Chart($card.find(".dd-chart")[0], {
					data: {
						labels: c.labels || [],
						datasets: [{ name: c.title || "", values: c.values || [], chartType: c.chart_type || "bar" }],
					},
					type: c.chart_type || "bar",
					colors: [c.color || "#2563eb"],
				});
			} catch (e) {
				$card.find(".dd-chart").html(
					'<ul class="small">' +
						(c.labels || []).map((l, i) => `<li>${frappe.utils.escape_html(String(l))}: ${c.values[i]}</li>`).join("") +
						"</ul>"
				);
			}
		});
		data.tables.forEach((t) => {
			const $card = $(`<div class="card mb-3"><div class="card-body"><h6>${frappe.utils.escape_html(t.title_ar || t.title || "")}</h6></div></div>`);
			const $table = $(`<table class="table table-sm"><thead><tr>${t.columns.map((c) => `<th>${frappe.utils.escape_html(c)}</th>`).join("")}</tr></thead><tbody></tbody></table>`);
			(t.rows || []).forEach((r) => {
				$table.find("tbody").append(`<tr>${t.columns.map((c) => `<td>${frappe.utils.escape_html(String(r[c] ?? ""))}</td>`).join("")}</tr>`);
			});
			$card.find(".card-body").append($table);
			$p.append($card);
		});
		if (data.shortcuts.length) {
			const $card = $('<div class="card mb-3"><div class="card-body"><h6>' + __("Shortcuts") + "</h6></div></div>");
			data.shortcuts.forEach((s) => {
				(s.links || []).forEach((l) => {
					$card.find(".card-body").append(
						`<a class="btn btn-default btn-sm me-2 mb-2" href="/app/${(l.route || "").replace(/^\//, "")}">${frappe.utils.escape_html(l.label || l.route || "")}</a>`
					);
				});
			});
			$p.append($card);
		}
		if (!data.kpis.length && !data.charts.length && !data.tables.length && !data.shortcuts.length) {
			$p.append('<p class="text-muted">' + __("Nothing to preview — check role/company scope or widget permissions.") + "</p>");
		}
	}

	$body.find('[data-action="preview"]').on("click", function () {
		if (!userField.get_value()) {
			frappe.msgprint(__("Pick a preview user."));
			return;
		}
		frappe.call({
			method: `${API}.dashboard_data`,
			args: { username: userField.get_value() },
			freeze: true,
			freeze_message: __("Running widgets…"),
			callback: (r) => renderPreview(r.message || {}),
		});
	});

	$body.find('[data-action="edit"]').on("click", function () {
		if (!currentDashboard) return;
		frappe.set_route("Form", "Dynamic Dashboard", currentDashboard);
	});
};
