/* Dynamic Activities — إدارة الأنشطة الديناميكية
 * Dynamic activities only (is_system=0): create / edit / status / delete,
 * branch assignment + unassign, workflow bind/unbind, scope provisioning
 * (warehouses + COA root + optional cost center).
 * Static (app-bound) activities are intentionally not shown or editable here.
 * Backend: omnexa_core.omnexa_core.activity_manager
 */
frappe.pages["activity-landscape"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Dynamic Activities"),
		single_column: true,
	});

	const API = "omnexa_core.omnexa_core.activity_manager";
	const isRtl = (frappe.boot.lang || "").startsWith("ar");
	const T = (ar, en) => (isRtl ? ar : en);
	const esc = (v) => frappe.utils.escape_html(String(v ?? ""));

	let land = null;
	let dynNames = new Set();

	const $wrap = $(`
		<div class="act-land">
			<style>
			.act-land .summary{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px}
			.act-land .stat{background:#fffdf8;border:1px solid #efe9dc;border-radius:10px;padding:10px 16px;min-width:120px}
			.act-land .stat b{display:block;font-size:20px}
			.act-land .stat span{font-size:11px;color:#8a8172}
			.act-land table{width:100%;border-collapse:collapse;font-size:12.5px;background:#fff}
			.act-land th,.act-land td{border:1px solid #efe9dc;padding:6px 8px;text-align:start;vertical-align:top}
			.act-land th{background:#f6f2e9;position:sticky;top:0}
			.act-land .badge{display:inline-block;padding:1px 8px;border-radius:999px;font-size:11px;font-weight:700}
			.act-land .b-dyn{background:#e8ecf8;color:#3d5a99}
			.act-land .b-off{background:#f3e8e8;color:#8a4a4a}
			.act-land .br-item{display:inline-flex;align-items:center;gap:4px;background:#f3efe6;border-radius:6px;padding:1px 6px;margin:1px 2px 1px 0;font-size:11px}
			.act-land .br-item button{border:none;background:none;cursor:pointer;color:#a5443a;font-weight:700;padding:0 2px}
			.act-land .wf-item{display:inline-flex;align-items:center;gap:4px;background:#e2f1ee;border-radius:6px;padding:1px 6px;margin:1px 2px 1px 0;font-size:11px;color:#166e63}
			.act-land .wf-item button{border:none;background:none;cursor:pointer;color:#a5443a;font-weight:700;padding:0 2px}
			.act-land .apps{color:#8a8172;font-size:11px}
			.act-land .br{font-size:11px;color:#555}
			.act-land .row-actions{white-space:nowrap}
			.act-land .row-actions .btn{margin-inline-end:3px}
			</style>
			<div class="d-flex align-items-center mb-2" style="gap:10px;flex-wrap:wrap">
				<h3 style="margin:0">${esc(T("إدارة الأنشطة الديناميكية", "Dynamic Activities"))}</h3>
				<button class="btn btn-primary btn-sm" data-action="new">${esc(T("+ نشاط جديد", "+ New Activity"))}</button>
				<button class="btn btn-default btn-sm" data-action="wizard">${esc(T("معالج الإعداد", "Setup Wizard"))}</button>
				<button class="btn btn-default btn-sm" data-action="reload">${esc(T("تحديث", "Reload"))}</button>
			</div>
			<p class="apps" style="margin:-6px 0 10px">${esc(T("الأنشطة الديناميكية يُنشئها المستخدم وتُسند للفرع عبر Branch Activity — الأنشطة الثابتة المرتبطة بالتطبيقات لا تُدار من هنا.", "Dynamic activities are user-created and assigned to branches via Branch Activity — app-bound static activities are managed elsewhere."))}</p>
			<div class="summary" data-field="summary"></div>
			<div style="max-height:70vh;overflow:auto"><table><thead><tr>
				<th>${esc(T("الكود", "Code"))}</th><th>${esc(T("الاسم", "Name"))}</th><th>${esc(T("القطاع", "Sector"))}</th>
				<th>${esc(T("الحالة", "Status"))}</th><th>${esc(T("الفروع", "Branches"))}</th><th>${esc(T("سير العمل", "Workflow"))}</th>
				<th>${esc(T("إجراءات", "Actions"))}</th>
			</tr></thead><tbody data-field="dynamic"></tbody></table></div>
		</div>
	`);
	$(page.body).append($wrap);

	function dynLinks(activity) {
		return (land.branch_assignments || []).filter((b) => b.activity === activity);
	}

	function dynTemplates(activity) {
		return (land.activity_templates || []).filter((x) => x.activity === activity && x.workflow_template);
	}

	function render() {
		const dyn = (land.dynamic_records || []);
		dynNames = new Set(dyn.map((a) => a.name));
		const links = (land.branch_assignments || []).filter((b) => dynNames.has(b.activity));
		const tpls = (land.activity_templates || []).filter((x) => dynNames.has(x.activity));
		const active = dyn.filter((a) => a.status === "Active").length;

		const $sum = $wrap.find('[data-field="summary"]').empty();
		[
			[T("أنشطة ديناميكية", "Dynamic activities"), dyn.length, "b-dyn"],
			[T("نشطة", "Active"), active, "b-dyn"],
			[T("موقوفة/متقاعدة", "Suspended/Retired"), dyn.length - active, "b-off"],
			[T("روابط فروع", "Branch links"), links.length, ""],
			[T("قوالب سير عمل", "Workflow templates"), tpls.length, ""],
		].forEach(([label, val, cls]) => {
			$sum.append(`<div class="stat"><b>${val}</b><span>${esc(label)}</span></div>`);
		});

		const $dy = $wrap.find('[data-field="dynamic"]').empty();
		if (!dyn.length) {
			$dy.append(`<tr><td colspan="7" class="text-muted">${esc(T("لا توجد أنشطة ديناميكية — أنشئ أول نشاط", "No dynamic activities — create the first one"))}</td></tr>`);
		}
		dyn.forEach((a) => {
			const branches = dynLinks(a.name).map((b) =>
				`<span class="br-item">${esc(b.branch)}
					<button data-unassign="${esc(b.name)}" title="${esc(T("فك الربط", "Unassign"))}">✕</button>
				 </span>`).join("") || '<span class="apps">—</span>';
			const wfs = dynTemplates(a.name).map((t) =>
				`<span class="wf-item">${esc(t.title || t.workflow_template)}
					<button data-unbind="${esc(t.name)}" title="${esc(T("فك الربط", "Unbind"))}">✕</button>
				 </span>`).join("") || '<span class="apps">—</span>';
			const statusCls = a.status === "Active" ? "b-dyn" : "b-off";
			$dy.append(`<tr data-activity="${esc(a.name)}">
				<td>${esc(a.activity_code)}</td>
				<td><b>${esc(a.activity_name_en)}</b><br><span class="apps">${esc(a.activity_name_ar)}</span></td>
				<td>${esc(a.sector || "—")}</td>
				<td><span class="badge ${statusCls}">${esc(a.status)}</span></td>
				<td class="br">${branches}</td>
				<td>${wfs}</td>
				<td class="row-actions">
					<button class="btn btn-xs btn-default" data-act="edit">${esc(T("تعديل", "Edit"))}</button>
					<button class="btn btn-xs btn-default" data-act="assign">${esc(T("ربط فرع", "Assign"))}</button>
					<button class="btn btn-xs btn-default" data-act="wf">${esc(T("سير عمل", "Workflow"))}</button>
					<button class="btn btn-xs btn-default" data-act="provision">${esc(T("توفير نطاق", "Provision"))}</button>
					<button class="btn btn-xs btn-default" data-act="open">${esc(T("فتح", "Open"))}</button>
					<button class="btn btn-xs btn-danger" data-act="del">${esc(T("حذف", "Del"))}</button>
				</td>
			</tr>`);
		});
	}

	function call(method, args) {
		return new Promise((resolve, reject) => {
			frappe.call({
				method: `${API}.${method}`,
				args: args || {},
				callback: (r) => {
					if (r.exc) reject(r.exc); else resolve(r.message);
				},
			});
		});
	}

	function load() {
		frappe.call({
			method: `${API}.get_activity_landscape`,
			callback: (r) => {
				land = r.message || {};
				render();
			},
			error: () => frappe.msgprint(__("Failed to load activities")),
		});
	}

	function activityFormDialog(a) {
		const d = a || {};
		const fields = [
			{ fieldname: "activity_name_en", fieldtype: "Data", label: T("الاسم (EN) *", "Name (EN) *"), reqd: 1, default: d.activity_name_en || "" },
			{ fieldname: "activity_name_ar", fieldtype: "Data", label: T("الاسم (AR)", "Name (AR)"), default: d.activity_name_ar || "" },
			{ fieldname: "sector", fieldtype: "Data", label: T("القطاع", "Sector"), default: d.sector || "" },
			{ fieldname: "icon", fieldtype: "Data", label: T("أيقونة", "Icon"), default: d.icon || "🧩" },
			{ fieldname: "color", fieldtype: "Data", label: T("اللون", "Color"), default: d.color || "#6c757d" },
			{ fieldname: "status", fieldtype: "Select",
			  options: "Planned\nActive\nSuspended\nRetired", label: T("الحالة", "Status"),
			  default: d.status || "Active" },
			{ fieldname: "sort_order", fieldtype: "Int", label: T("الترتيب", "Sort order"), default: d.sort_order || 0 },
			{ fieldname: "description", fieldtype: "Small Text", label: T("الوصف", "Description"), default: d.description || "" },
		];
		frappe.prompt(fields, d.name ? T("تعديل النشاط", "Edit Activity") : T("نشاط ديناميكي جديد", "New Dynamic Activity"), async (data) => {
			try {
				if (d.name) {
					await call("update_dynamic_activity", Object.assign({ name: d.name }, data));
				} else {
					await call("create_dynamic_activity", data);
				}
				frappe.show_alert({ message: __("Done"), indicator: "green" });
				load();
			} catch (e) {
				frappe.msgprint(__(e.message || e));
			}
		});
	}

	function assignDialog(activity) {
		frappe.prompt(
			[
				{ fieldname: "branch", fieldtype: "Link", options: "Branch", label: T("الفرع", "Branch"), reqd: 1 },
				{ fieldname: "financial_mode", fieldtype: "Select",
				  options: "branch_dependent\nindependent", label: T("النمط المالي", "Financial Mode"),
				  default: "branch_dependent" },
				{ fieldname: "effective_from", fieldtype: "Date", label: T("ساري من", "Effective from") },
			],
			T("ربط النشاط بفرع", "Assign activity to branch"),
			(data) => {
				call("assign_activity_to_branch", {
					activity: activity,
					branch: data.branch,
					financial_mode: data.financial_mode,
					effective_from: data.effective_from || null,
				}).then(() => { frappe.show_alert({ message: __("Done"), indicator: "green" }); load(); })
					.catch((e) => frappe.msgprint(__(e.message || e)));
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
				call("bind_activity_workflow", { activity: activity, workflow_template: data.workflow_template })
					.then(() => { frappe.show_alert({ message: __("Done"), indicator: "green" }); load(); })
					.catch((e) => frappe.msgprint(__(e.message || e)));
			}
		);
	}

	function provisionDialog(activity) {
		frappe.prompt(
			[
				{ fieldname: "branch", fieldtype: "Link", options: "Branch", label: T("الفرع", "Branch"), reqd: 1 },
				{ fieldname: "warehouse_type", fieldtype: "Select",
				  options: "Raw Material\nFinished Goods\nTransit\nQuarantine\nConsignment\nGeneral\nOther",
				  label: T("نوع المخزن الرئيسي", "Main Warehouse Type"), default: "General" },
				{ fieldname: "create_cost_center", fieldtype: "Check",
				  label: T("إنشاء مركز تكلفة مخصص", "Create dedicated Cost Center"), default: 0 },
			],
			T("توفير نطاق النشاط", "Provision activity scope"),
			async (data) => {
				try {
					const r = await call("provision_activity_scope", {
						activity: activity,
						branch: data.branch,
						warehouse_type: data.warehouse_type,
						create_cost_center: data.create_cost_center ? 1 : 0,
					});
					const cov = r.coverage || {};
					const covTxt = Object.entries(cov).map(([k, v]) => `${k}: ${v ?? "—"}`).join(" · ");
					frappe.msgprint({
						title: __("Provisioned"),
						message: `${__("Done")}<br><small>${esc(covTxt)}</small>`,
						indicator: "green",
					});
					load();
				} catch (e) {
					frappe.msgprint(__(e.message || e));
				}
			}
		);
	}

	$wrap.on("click", "[data-action='reload']", load);
	$wrap.on("click", "[data-action='wizard']", () => frappe.set_route("activity-setup-wizard"));
	$wrap.on("click", "[data-action='new']", () => activityFormDialog(null));

	$wrap.on("click", "[data-unassign]", function (e) {
		e.stopPropagation();
		const name = $(this).data("unassign");
		frappe.confirm(__("Remove this branch assignment?"), async () => {
			try {
				await call("unassign_activity_from_branch", { name });
				load();
			} catch (err) { frappe.msgprint(__(err.message || err)); }
		});
	});
	$wrap.on("click", "[data-unbind]", function (e) {
		e.stopPropagation();
		const name = $(this).data("unbind");
		frappe.confirm(__("Unbind this workflow template?"), async () => {
			try {
				await call("unbind_activity_workflow", { name });
				load();
			} catch (err) { frappe.msgprint(__(err.message || err)); }
		});
	});
	$wrap.on("click", "[data-act]", function () {
		const activity = $(this).closest("tr").data("activity");
		const a = $(this).data("act");
		if (a === "edit") {
			const rec = (land.dynamic_records || []).find((x) => x.name === activity);
			activityFormDialog(rec);
		} else if (a === "assign") assignDialog(activity);
		else if (a === "wf") workflowDialog(activity);
		else if (a === "provision") provisionDialog(activity);
		else if (a === "open") frappe.set_route("Form", "Activity", activity);
		else if (a === "del") {
			frappe.confirm(__("Delete this dynamic activity? This cannot be undone."), async () => {
				try {
					await call("delete_dynamic_activity", { name: activity });
					frappe.show_alert({ message: __("Deleted"), indicator: "green" });
					load();
				} catch (err) { frappe.msgprint(__(err.message || err)); }
			});
		}
	});

	load();
};
