// Unified Master Data screens — applies shared visual identity classes.
(function () {
	const SCREENS = { Company: "md-company", Branch: "md-branch", Activity: "md-activity" };
	Object.keys(SCREENS).forEach(function (dt) {
		frappe.ui.form.on(dt, {
			refresh(frm) {
				const formEl = frm.wrapper && frm.wrapper.length
					? frm.wrapper[0]
					: document.querySelector(".form-page");
				if (formEl) {
					formEl.classList.add("master-data-screen", SCREENS[dt]);
				}
			},
		});
	});
})();
