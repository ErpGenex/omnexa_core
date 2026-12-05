frappe.pages["access-matrix"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Access Matrix"),
		single_column: true,
	});

	const API = "omnexa_core.omnexa_core.access_mgmt.api";
	let allRows = [];
	const MAX_RENDER = 800;

	const $body = $(`
		<div class="access-matrix">
			<div class="d-flex mb-3 align-items-center" style="gap:8px">
				<input class="form-control" data-field="role-filter" placeholder="${__("Filter by role (comma-separated)…")}" style="max-width:380px">
				<input class="form-control" data-field="doctype-filter" placeholder="${__("Filter by DocType…")}" style="max-width:220px">
				<button class="btn btn-primary" data-action="reload">${__("Load")}</button>
				<span class="text-muted small" data-field="count"></span>
			</div>
			<div style="overflow:auto;max-height:75vh">
				<table class="table table-bordered table-sm" style="font-size:12px">
					<thead style="position:sticky;top:0;background:#f7f7f7">
						<tr>
							<th>DocType</th><th>Role</th><th>Lvl</th>
							<th>R</th><th>W</th><th>C</th><th>S</th><th>X</th><th>A</th><th>Del</th><th>Rep</th><th>Exp</th><th>Print</th><th>Owner</th>
						</tr>
					</thead>
					<tbody data-field="rows"></tbody>
				</table>
			</div>
		</div>
	`);
	$(page.body).append($body);

	function cell(on) {
		return on ? '<span style="color:#16a34a;font-weight:bold">●</span>' : '<span class="text-muted">·</span>';
	}

	function render() {
		const dtFilter = ($body.find('[data-field="doctype-filter"]').val() || "").toLowerCase();
		const rows = allRows
			.filter((r) => !dtFilter || r.doctype.toLowerCase().includes(dtFilter))
			.slice(0, MAX_RENDER);
		const $tb = $body.find('[data-field="rows"]').empty();
		rows.forEach((r) => {
			const p = r.perms;
			$tb.append(`<tr>
				<td>${frappe.utils.escape_html(r.doctype)}</td>
				<td>${frappe.utils.escape_html(r.role)}</td>
				<td>${r.permlevel}</td>
				<td>${cell(p.read)}</td><td>${cell(p.write)}</td><td>${cell(p.create)}</td>
				<td>${cell(p.submit)}</td><td>${cell(p.cancel)}</td><td>${cell(p.amend)}</td>
				<td>${cell(p.delete)}</td><td>${cell(p.report)}</td><td>${cell(p.export)}</td>
				<td>${cell(p.print)}</td><td>${cell(p.if_owner)}</td>
			</tr>`);
		});
		$body.find('[data-field="count"]').text(
			__("{0} rows (showing {1})", [allRows.length, rows.length]) +
				(allRows.length > MAX_RENDER ? __(" — refine filters") : "")
		);
	}

	$body.find('[data-action="reload"]').on("click", function () {
		frappe.call({
			method: `${API}.get_access_matrix`,
			args: { roles: $body.find('[data-field="role-filter"]').val() || "" },
			freeze: true,
			freeze_message: __("Building matrix…"),
			callback: (r) => {
				allRows = r.message || [];
				render();
			},
		});
	});
	$body.find('[data-field="doctype-filter"]').on("input", render);

	// initial load (all roles — server-side)
	$body.find('[data-action="reload"]').trigger("click");
};
