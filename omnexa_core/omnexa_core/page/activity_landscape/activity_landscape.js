/* Activity Landscape — لوحة الأنشطة الثابتة والديناميكية
 * Static activities : ActivitySpec registry + is_system=1 records (app-bound)
 * Dynamic activities : is_system=0 records, assignable to any branch,
 *                      bindable to visual Workflow Templates.
 * Backend: omnexa_core.omnexa_core.activity_manager
 */
frappe.pages["activity-landscape"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Activity Landscape"),
		single_column: true,
	});

	const API = "omnexa_core.omnexa_core.activity_manager";
	const isRtl = (frappe.boot.lang || "").startsWith("ar");
	const T = (ar, en) => (isRtl ? ar : en);
	const esc = (v) => frappe.utils.escape_html(String(v ?? ""));

	let land = null;

	const $wrap = $(`
		<div class="act-land">
			<style>
			.act-land .summary{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px}
			.act-land .stat{background:#fffdf8;border:1px solid #efe9dc;border-radius:10px;padding:10px 16px;min-width:120px}
			.act-land .stat b{display:block;font-size:20px}
			.act-land .stat span{font-size:11px;color:#8a8172}
			.act-land h4{margin:18px 0 8px;font-size:14px;font-weight:800}
			.act-land table{width:100%;border-collapse:collapse;font-size:12.5px;background:#fff}
			.act-land th,.act-land td{border:1px solid #efe9dc;padding:6px 8px;text-align:start;vertical-align:top}
			.act-land th{background:#f6f2e9;position:sticky;top:0}
			.act-land .badge{display:inline-block;padding:1px 8px;border-radius:999px;font-size:11px;font-weight:700}
			.act-land .b-sys{background:#e6f2e8;color:#3f7d4e}
			.act-land .b-dyn{background:#e8ecf8;color:#3d5a99}
			.act-land .b-reg{background:#f3e8f7;color:#7d3c98}
			.act-land .apps{color:#8a8172;font-size:11px}
			.act-land .br{font-size:11px;color:#555}
			</style>
			<div class="d-flex align-items-center mb-2" style="gap:10px">
				<h3 style="margin:0">${esc(T("خريطة الأنشطة", "Activity Landscape"))}</h3>
				<button class="btn btn-primary btn-sm" data-action="new">${esc(T("+ نشاط جديد", "+ New Activity"))}</button>
				<button class="btn btn-default btn-sm" data-action="reload">${esc(T("تحديث", "Reload"))}</button>
			</div>
			<div class="summary" data-field="summary"></div>
			<h4>${esc(T("الأنشطة الثابتة — مرتبطة بالتطبيقات", "Static — app-bound activities"))}</h4>
			<div style="max-height:320px;overflow:auto"><table><thead><tr>
				<th>${esc(T("المعرف", "ID"))}</th><th>${esc(T("الاسم EN", "Name EN"))}</th><th>${esc(T("الاسم AR", "Name AR"))}</th>
				<th>${esc(T("التطبيقات", "Apps"))}</th><th>${esc(T("CoA"))}</th><th>${esc(T("السجلات", "Records"))}</th>
			</tr></thead><tbody data-field="static"></tbody></table></div>
			<h4>${esc(T("الأنشطة الديناميكية — ينشئها المستخدم", "Dynamic — user-created activities"))}</h4>
			<div style="max-height:420px;overflow:auto"><table><thead><tr>
				<th>${esc(T("الكود", "Code"))}</th><th>${esc(T("الاسم", "Name"))}</th><th>${esc(T("القطاع", "Sector"))}</th>
				<th>${esc(T("الحالة", "Status"))}</th><th>${esc(T("الفروع", "Branches"))}</th><th>${esc(T("سير العمل", "Workflow"))}</th>
				<th>${esc(T("إجراءات", "Actions"))}</th>
			</tr></thead><tbody data-field="dynamic"></tbody></table></div>
		</div>
	`);
	$(page.body).append($wrap);

	function branchesOf(activity) {
		return (land.branch_assignments || [])
			.filter((b) => b.activity === activity)
			.map((b) => `${esc(b.branch)} <span class="apps">(${esc(b.financial_mode || "")})</span>`)
			.join("<br>") || '<span class="apps">—</span>';
	}

	function templateOf(activity) {
		const t = (land.activity_templates || []).find((x) => x.activity === activity && x.workflow_template);
		return t ? esc(t.workflow_template) : '<span class="apps">—</span>';
	}

	function render() {
		const dyn = land.dynamic_records || [];
		const sys = land.system_records || [];
		const $sum = $wrap.find('[data-field="summary"]').empty();
		[
			[T("ثابت (Registry)", "Static (Registry)"), (land.static_registry || []).length, "b-reg"],
			[T("نظامي", "System"), sys.length, "b-sys"],
			[T("ديناميكي", "Dynamic"), dyn.length, "b-dyn"],
			[T("روابط فروع", "Branch links"), (land.branch_assignments || []).length, ""],
			[T("قوالب سير عمل", "Workflow templates"), (land.activity_templates || []).length, ""],
		].forEach(([label, val, cls]) => {
			$sum.append(`<div class="stat"><b>${val}</b><span>${esc(label)}</span></div>`);
		});

		// Static: merge registry specs + system records
		const $st = $wrap.find('[data-field="static"]').empty();
		(land.static_registry || []).forEach((s) => {
			const recs = sys.filter((r) => r.activity_code === s.id || r.name === s.id);
			$st.append(`<tr>
				<td><span class="badge b-reg">REG</span> ${esc(s.id)}</td>
				<td>${esc(s.label_en)}</td><td>${esc(s.label_ar)}</td>
				<td class="apps">${esc((s.vertical_apps || []).join(", ")) || "—"}</td>
				<td>${esc(s.coa_extension_key)}</td>
				<td>${recs.length ? recs.map((r) => esc(r.name)).join("<br>") : '<span class="apps">—</span>'}</td>
			</tr>`);
		});
		sys.forEach((r) => {
			if ((land.static_registry || []).some((s) => s.id === r.activity_code || s.id === r.name)) return;
			$st.append(`<tr>
				<td><span class="badge b-sys">SYS</span> ${esc(r.activity_code || r.name)}</td>
				<td>${esc(r.activity_name_en)}</td><td>${esc(r.activity_name_ar)}</td>
				<td class="apps">${esc(r.app_slug || "—")}</td><td>—</td>
				<td>${esc(r.name)}</td>
			</tr>`);
		});

		// Dynamic
		const $dy = $wrap.find('[data-field="dynamic"]').empty();
		if (!dyn.length) {
			$dy.append(`<tr><td colspan="7" class="text-muted">${esc(T("لا توجد أنشطة ديناميكية", "No dynamic activities"))}</td></tr>`);
		}
		dyn.forEach((a) => {
			$dy.append(`<tr data-activity="${esc(a.name)}">
				<td>${esc(a.activity_code)}</td>
				<td><b>${esc(a.activity_name_en)}</b><br><span class="apps">${esc(a.activity_name_ar)}</span></td>
				<td>${esc(a.sector || "—")}</td>
				<td><span class="badge ${a.status === "Active" ? "b-dyn" : ""}">${esc(a.status)}</span></td>
				<td class="br">${branchesOf(a.name)}</td>
				<td>${templateOf(a.name)}</td>
				<td style="white-space:nowrap">
					<button class="btn btn-xs btn-default" data-act="assign">${esc(T("ربط فرع", "Assign"))}</button>
					<button class="btn btn-xs btn-default" data-act="wf">${esc(T("سير عمل", "Workflow"))}</button>
					<button class="btn btn-xs btn-default" data-act="open">${esc(T("فتح", "Open"))}</button>
				</td>
			</tr>`);
		});
	}

	function load() {
		frappe.call({
			method: `${API}.get_activity_landscape`,
			callback: (r) => {
				land = r.message || {};
				render();
			},
			error: () => frappe.msgprint(__("Failed to load activity landscape")),
		});
	}

	function assignDialog(activity) {
		frappe.prompt(
			[
				{ fieldname: "branch", fieldtype: "Link", options: "Branch", label: T("الفرع", "Branch"), reqd: 1 },
				{ fieldname: "financial_mode", fieldtype: "Select",
				  options: "branch_dependent\nindependent", label: T("النمط المالي", "Financial Mode"),
				  default: "branch_dependent" },
			],
			T("ربط النشاط بفرع", "Assign activity to branch"),
			(data) => {
				frappe.call({
					method: `${API}.assign_activity_to_branch`,
					args: {
						activity: activity,
						branch: data.branch,
						financial_mode: data.financial_mode,
					},
					callback: () => { frappe.show_alert({ message: __("Done"), indicator: "green" }); load(); },
				});
			}
		);
	}

	function workflowDialog(activity) {
		frappe.prompt(
			[
				{ fieldname: "workflow_template", fieldtype: "Link", options: "Workflow Template",
				  label: T("قالب سير العمل", "Workflow Template"), reqd: 1,
				  description: T("صمّم القالب بصرياً في Workflow Designer ثم انشره", "Design the template visually in Workflow Designer, then publish") },
			],
			T("ربط سير عمل بالنشاط", "Bind workflow to activity"),
			(data) => {
				frappe.call({
					method: `${API}.bind_activity_workflow`,
					args: { activity: activity, workflow_template: data.workflow_template },
					callback: () => { frappe.show_alert({ message: __("Done"), indicator: "green" }); load(); },
				});
			}
		);
	}

	$wrap.on("click", "[data-action='reload']", load);
	$wrap.on("click", "[data-action='new']", () => frappe.set_route("activity-setup-wizard"));
	$wrap.on("click", "[data-act]", function () {
		const act = $(this).closest("tr").data("activity");
		const a = $(this).data("act");
		if (a === "assign") assignDialog(act);
		else if (a === "wf") workflowDialog(act);
		else if (a === "open") frappe.set_route("Form", "Activity", act);
	});

	load();
};
