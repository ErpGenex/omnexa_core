// Copyright (c) 2026, Omnexa and contributors
// License: MIT. See license.txt
// Desk: show a leading SVG icon on workspace shortcut tiles (Frappe core stores icon but does not render it).

(function () {
	"use strict";

	function patch_shortcut_icons() {
		const WF = frappe.widget && frappe.widget.widget_factory;
		if (!WF || !WF.shortcut || WF.shortcut.__omnexa_ws_icon_patched) {
			return true;
		}
		const Base = WF.shortcut;

		class ShortcutWithLeadingIcon extends Base {
			set_title(max_chars) {
				let base = this.title || this.label || this.name;
				let title = max_chars ? frappe.ellipsis(base, max_chars) : base;
				const icon_name = this._omnexa_ws_leading_icon();
				const lead = icon_name
					? frappe.utils.icon(icon_name, "sm", "", "", "omnexa-ws-sc-ic")
					: "";
				const esc = frappe.utils.escape_html(__(title));
				this.title_field[0].innerHTML = `${lead}<span class="ellipsis" title="${esc}">${__(title)}</span>`;
				if (max_chars) {
					this.title_field[0].setAttribute("title", this.title || this.label);
				}
				if (this.subtitle) {
					this.subtitle_field.html(this.subtitle);
				}
			}

			_omnexa_ws_leading_icon() {
				const VALID = /^(es-line-|es-solid-|es-small-|fa-|material-icons|ion-|ti-)/;
				const ALIAS = {
					"graduation-cap": "es-line-certificates",
					"hospital": "es-line-security",
					"plant": "es-line-activity",
					"car": "es-line-filetype",
					"child": "es-line-people",
					"utensils": "es-line-activity",
					"plane": "es-line-globe",
					"dashboard": "es-line-dashboard",
					"users": "es-line-people",
					"setting": "es-line-settings",
					"settings": "es-line-settings",
					"credit-card": "es-line-payments",
					"dollar-sign": "es-line-payments",
					"bank": "es-line-payments",
					"receipt": "es-line-payments",
					"accounting": "es-line-payments",
					"tax": "es-line-payments",
					"chart": "es-line-chart",
					"bar-chart": "es-line-chart",
					"bar-chart-2": "es-line-chart",
					"pie-chart": "es-line-chart",
					"trending-up": "es-line-arrow-up-right",
					"calendar": "es-line-calender",
					"clock": "es-line-time",
					"bell": "es-line-notifications",
					"notification": "es-line-notifications",
					"book": "es-line-book",
					"book-open": "es-line-book",
					"award": "es-line-certificates",
					"star": "es-line-star",
					"heart": "es-line-heart",
					"shield": "es-line-security",
					"lock": "es-line-lock",
					"unlock": "es-line-unlock",
					"search": "es-line-search",
					"home": "es-line-home",
					"globe": "es-line-globe",
					"web": "es-line-web",
					"link": "es-line-link",
					"file": "es-line-filetype",
					"file-text": "es-line-article",
					"edit": "es-line-edit",
					"copy": "es-line-copy",
					"trash-2": "es-line-delete",
					"check": "es-line-check",
					"check-circle": "es-line-check",
					"alert-circle": "es-line-alert-circle",
					"alert-triangle": "es-line-alert-triangle",
					"alert-octagon": "es-line-alert-triangle",
					"help-circle": "es-line-question",
					"package": "es-line-storage",
					"box": "es-line-storage",
					"database": "es-line-storage",
					"stock": "es-line-storage",
					"truck": "es-line-storage",
					"shopping-cart": "es-line-storage",
					"shopping-bag": "es-line-storage",
					"grid": "es-line-tiles",
					"layers": "es-line-tiles",
					"layout": "es-line-dashboard",
					"list": "es-line-table-view",
					"columns": "es-line-table-view",
					"clipboard": "es-line-notes",
					"message-circle": "es-line-chat",
					"map": "es-line-location",
					"map-pin": "es-line-pin",
					"organization": "es-line-group",
					"users-alt": "es-line-people",
					"share": "es-line-share",
					"share-2": "es-line-share",
					"upload": "es-line-upload",
					"smartphone": "es-line-mobile",
					"zap": "es-line-zap",
					"sun": "es-line-sparkle",
					"smile": "es-line-emoji",
					"play": "es-solid-play",
					"workflow": "es-line-progress",
					"tool": "es-line-settings",
					"sliders": "es-line-settings",
					"briefcase": "es-line-manage",
					"target": "es-line-status",
					"quality": "es-line-star",
					"activity": "es-line-activity",
					"thermometer": "es-line-activity",
					"plant": "es-line-activity",
					"utensils": "es-line-activity",
				};
				if (this.icon) {
					if (VALID.test(this.icon)) return this.icon;
					return ALIAS[this.icon] || "es-line-filetype";
				}
				const t = (this.type || "").toLowerCase();
				if (t === "report") {
					return "es-line-reports";
				}
				if (t === "url") {
					return "es-line-link";
				}
				if (t === "dashboard") {
					return "es-line-dashboard";
				}
				const dt = (this.link_to || "").toLowerCase();
				const ENT = [
					[/student| pupil| pupil/, "es-line-certificates"],
					[/employee|staff|hr[_ ]/, "es-line-people"],
					[/customer|client|patient/, "es-line-customer"],
					[/supplier|vendor/, "es-line-people"],
					[/invoice|payment|salary|payroll|fee|billing/, "es-line-payments"],
					[/account|gl|journal|budget|expense/, "es-line-chart"],
					[/asset|equipment|fixed/, "es-line-storage"],
					[/item|product|inventory|stock/, "es-line-storage"],
					[/course|subject|class|lesson|curriculum/, "es-line-book"],
					[/exam|assessment|grade|result|quiz/, "es-line-quiz"],
					[/attendance|leave|shift/, "es-line-time"],
					[/appointment|visit|encounter/, "es-line-calender"],
					[/document|file|report|transcript/, "es-line-article"],
					[/settings|config|setup/, "es-line-settings"],
					[/user|member|party|contact/, "es-line-people"],
				];
				for (const [re, ic] of ENT) {
					if (re.test(dt)) return ic;
				}
				return "es-line-filetype";
			}
		}

		Object.defineProperty(ShortcutWithLeadingIcon, "__omnexa_ws_icon_patched", { value: true });
		WF.shortcut = ShortcutWithLeadingIcon;
		return true;
	}

	function try_patch(attempts) {
		if (patch_shortcut_icons()) {
			return;
		}
		if (attempts > 80) {
			return;
		}
		setTimeout(() => try_patch(attempts + 1), 50);
	}

	function mount_workspace_shortcut_icons() {
		if (!window.frappe || !frappe.boot || frappe.session.user === "Guest") return;
		if (window.__workspace_shortcut_icons_mounted) return;
		window.__workspace_shortcut_icons_mounted = true;
		try_patch(0);
	}

	if (document.readyState === "loading") {
		document.addEventListener("DOMContentLoaded", mount_workspace_shortcut_icons);
	} else {
		mount_workspace_shortcut_icons();
	}
	$(window).on("load", mount_workspace_shortcut_icons);
})();
