frappe.pages["my-dashboard"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("My Dashboard"),
		single_column: true,
	});

	const $body = $('<div class="my-dashboard"><p class="text-muted">' + __("Loading…") + "</p></div>");
	$(page.body).append($body);

	frappe.call({
		method: "omnexa_core.omnexa_core.access_mgmt.api.dashboard_data",
		args: {},
		freeze: true,
		freeze_message: __("Loading dashboard…"),
		callback: (r) => render(r.message || {}),
	});

	function render(data) {
		const $root = $body.empty();
		if (data.dashboard) {
			$root.append(`<h4 class="mb-3">${frappe.utils.escape_html(data.dashboard)}</h4>`);
		}

		if (data.kpis.length) {
			const $row = $('<div class="row mb-3"></div>');
			data.kpis.forEach((k) => {
				$row.append(`<div class="col-md-3 col-6 mb-2"><div class="card"><div class="card-body py-2">
					<div class="small text-muted">${frappe.utils.escape_html(k.title_ar || k.title || "")}</div>
					<div class="h4 mb-0" style="color:${k.color || "#2563eb"}">${k.value}</div>
				</div></div></div>`);
			});
			$root.append($row);
		}

		data.charts.forEach((c) => {
			const $card = $(`<div class="card mb-3"><div class="card-body"><h6>${frappe.utils.escape_html(c.title_ar || c.title || "")}</h6><div style="height:240px"></div></div></div>`);
			$root.append($card);
			try {
				new frappe.Chart($card.find("div").last()[0], {
					data: {
						labels: c.labels || [],
						datasets: [{ name: c.title || "", values: c.values || [], chartType: c.chart_type || "bar" }],
					},
					type: c.chart_type || "bar",
					colors: [c.color || "#2563eb"],
				});
			} catch (e) { /* chart lib optional */ }
		});

		data.tables.forEach((t) => {
			const $card = $(`<div class="card mb-3"><div class="card-body"><h6>${frappe.utils.escape_html(t.title_ar || t.title || "")}</h6></div></div>`);
			const $table = $(`<table class="table table-sm table-hover"><thead><tr>${t.columns.map((c) => `<th>${frappe.utils.escape_html(c)}</th>`).join("")}</tr></thead><tbody></tbody></table>`);
			(t.rows || []).slice(0, 15).forEach((r) => {
				$table.find("tbody").append(
					`<tr>${t.columns
						.map((c) => {
							let v = r[c];
							let label;
							if (t.schedule && c === "name") {
								label = `<a href="/app/${r.doctype}/${encodeURIComponent(v)}">${frappe.utils.escape_html(String(v))}</a>`;
							} else if (t.schedule && c === "doctype") {
								label = frappe.utils.escape_html(String(v ?? ""));
							} else if (t.doctype && c === "name") {
								label = `<a href="/app/${t.doctype}/${encodeURIComponent(v)}">${frappe.utils.escape_html(String(v))}</a>`;
							} else {
								label = frappe.utils.escape_html(String(v ?? ""));
							}
							return `<td>${label}</td>`;
						})
						.join("")}</tr>`
				);
			});
			$card.find(".card-body").append($table);
			$root.append($card);
		});

		data.shortcuts.forEach((s) => {
			(s.links || []).forEach((l) => {
				$root.append(
					`<a class="btn btn-default btn-sm me-2 mb-2" href="/app/${(l.route || "").replace(/^\//, "")}">${frappe.utils.escape_html(l.label || l.route || "")}</a>`
				);
			});
		});

		if (!data.kpis.length && !data.charts.length && !data.tables.length && !data.shortcuts.length) {
			$root.html('<p class="text-muted">' + __("No dashboard configured for your roles yet.") + "</p>");
		}
	}
};
