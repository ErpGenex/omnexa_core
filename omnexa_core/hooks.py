app_name = "omnexa_core"
app_title = "ERPGENEX — Core"
app_publisher = "ErpGenEx"
app_description = "Core platform for ERPGENEX (omnexa_core)"
app_email = "dev@erpgenex.com"
app_license = "mit"

from omnexa_core.omnexa_core.doctype_event_registry import build_global_doc_event_handlers

# Apps
# ------------------

# NOTE:
# Do not set required_apps here, because many dependent apps already require omnexa_core.
# Setting a reverse dependency causes recursive install loops (omnexa_core <-> omnexa_accounting, etc.).
#
# Full stack (``sites/apps.txt`` + optional GitHub org discovery) is installed automatically by default
# after ``bench install-app omnexa_core`` and on each migrate via ``install_required_site_apps``.
# Opt out of full-stack bootstrap with ``OMNEXA_AUTO_INSTALL_FULL_STACK_ON_CORE=0`` (core mandatory set only).
# After batch installs: optional full ``SiteMigration`` (``OMNEXA_AUTO_FINAL_MIGRATE_AFTER_STACK_BOOTSTRAP``)
# then desk sync; optional ``bench build`` (``OMNEXA_AUTO_BENCH_BUILD_AFTER_CORE_BOOTSTRAP``) for assets.
# On sites where core is already installed and apps are missing: ``bench --site <site> execute omnexa_core.install.sync_stack``
#
# Engineering: ``omnexa_engineering_consulting`` depends on core + PM only; ``omnexa_eng_*`` stub apps are optional.

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "omnexa_core",
# 		"logo": "/assets/omnexa_core/logo.png",
# 		"title": "Omnexa Core",
# 		"route": "/omnexa_core",
# 		"has_permission": "omnexa_core.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
app_include_css = [
	"/assets/omnexa_core/css/egx_desk_design_system.css?v=20261206",
	"/assets/omnexa_core/css/portal_theme.css?v=20261206",
	"/assets/omnexa_core/css/omnexa_core.css?v=20261222b",
	"/assets/omnexa_core/css/workspace_help_panel.css?v=20261206",
	"/assets/omnexa_core/css/classic_form_tabs.css?v=20261206",
	"/assets/omnexa_core/css/desk_context_switcher.css?v=20261215a",
	"/assets/omnexa_core/css/omnexa-finance-journey.css?v=20261206",
	"/assets/omnexa_core/css/demo_wizard.css?v=20261206",
	"/assets/omnexa_core/css/sidebar_categories.css?v=20261213d",
	"/assets/omnexa_core/css/unified_report_layout.css?v=20261213c",
	"/assets/omnexa_core/css/omnexa_navbar_scope.css?v=20261206",
	"/assets/omnexa_core/css/omnexa-desk.css?v=20261206",
	"/assets/omnexa_core/css/omnexa-enterprise.css?v=20261216a",
	"/assets/omnexa_core/css/master_data_screens.css?v=20261210",
	"/assets/omnexa_core/css/workspace_compact_header.css?v=20261214a",
	"/assets/omnexa_core/css/workspace_kpi_charts_panel.css?v=20261215b",
]
app_include_js = [
	"/assets/omnexa_core/js/csrf_token_guard.js?v=20261224a",
	"/assets/omnexa_core/js/route_aliases.js?v=20261209b",
	"/assets/omnexa_core/js/frappe_ready_shim.js?v=20261206",
	"/assets/omnexa_core/js/egx_desk_page_boot.js?v=20261206",
	"/assets/omnexa_core/js/egx_desk_dashboard.js?v=20261206",
	"/assets/omnexa_core/js/company_demo_data_hub.js?v=20261206",
	"/assets/omnexa_core/js/model_with_doctype_guard.js?v=20261206",
	"/assets/omnexa_core/js/workspace_shortcut_icons.js?v=20261206",
	"/assets/omnexa_core/js/workspace_desk_get_data_charts.js?v=20261206",
	"/assets/omnexa_core/js/form_layout_optimizer.js?v=20261216e",
	"/assets/omnexa_core/js/erpgenex_brand_desk.js?v=20261206",
	# "/assets/omnexa_core/js/desk_license_guard.js",  # DISABLED
	"/assets/omnexa_core/js/global_long_ops_progress.js?v=20261206",
	"/assets/omnexa_core/js/sell_pos_quick_action.js?v=20261206",
	"/assets/omnexa_core/js/company_branch_link_filters.js?v=20261206",
	"/assets/omnexa_core/js/omnexa_view_scope.js?v=20261209b",
	"/assets/omnexa_core/js/desk_navbar_form_scope.js?v=20261215a",
	"/assets/omnexa_core/js/activity_field_visibility.js?v=20261208",
	"/assets/omnexa_core/js/query_report_date_range_defaults.js?v=20261206",
	"/assets/omnexa_core/js/query_report_ux_enhancements.js?v=20261206",
	"/assets/omnexa_core/js/query_report_export_enhancements.js?v=20261206",
	"/assets/omnexa_core/js/query_report_period_presets.js?v=20261206",
	"/assets/omnexa_core/js/branch_eta_signing.js?v=20261206",
	"/assets/omnexa_core/js/desk_navbar_lang_activity.js?v=20261210",
	"/assets/omnexa_core/js/desk_route_aliases.js?v=20261215d",
	"/assets/omnexa_core/js/desk_context_switcher.js?v=20261214a",
	"/assets/omnexa_core/js/omnexa-desk.js?v=20261206",
	"/assets/omnexa_core/js/desk_clear_cache_logout.js?v=20261206",
	"/assets/omnexa_core/js/sidebar_categories.js?v=20261212b",
	"/assets/omnexa_core/js/finance_sidebar_brand.js?v=20261206",
	"/assets/omnexa_core/js/retail_pos.js?v=20261206",
	"/assets/omnexa_core/js/omnexa-finance-journey.js?v=20261206",
	"/assets/omnexa_core/js/omnexa-finance-journey-kit.js?v=20261206",
	"/assets/omnexa_core/js/finance-portal-registry.js?v=20261206",
	"/assets/omnexa_core/js/finance_portal_page_boot.js?v=20261206",
	"/assets/omnexa_core/js/finance-portal-factory.js?v=20261206",
	"/assets/omnexa_core/js/finance_borrower_dossier.js?v=20261206",
	"/assets/omnexa_core/js/finance_workcenter_routing.js?v=20261206",
	"/assets/omnexa_core/js/vertical-workcenter-kit.js?v=20261206",
	"/assets/omnexa_core/js/vertical-executive-hub.js?v=20261206",
	"/assets/omnexa_core/js/vertical-portal-desk.js?v=20261213a",
	"/assets/omnexa_core/js/socketio_site_fix.js?v=20261206",
	"/assets/omnexa_core/js/retail_product_manager.js?v=20261206",
	"/assets/omnexa_core/js/portal_loader.js?v=20261206",
	"/assets/omnexa_core/js/unified_report_layout.js?v=20261213e",
	"/assets/omnexa_core/js/report_org_context.js?v=20261215a",
	"/assets/omnexa_core/js/workspace_page_titles.js?v=20261215a",
	"/assets/omnexa_core/js/workspace_breadcrumb_context.js?v=20261215a",
	"/assets/omnexa_core/js/workspace_compact_header.js?v=20261215a",
	"/assets/omnexa_core/js/workspace_kpi_charts_panel.js?v=20261215c",
]

# Fallback logo URL if Navbar Settings has no app_logo value.
app_logo_url = "/assets/omnexa_core/images/erpgenex-logo.svg"

# ERPGenex is a desk application — the site root must land on the desk
# automatically instead of rendering the (nonexistent) website 404 page.
website_redirects = [
	{"source": r"^$", "target": "/app", "redirect_http_status": 302},
]

# include js, css files in header of web template
# web_include_css = "/assets/omnexa_core/css/omnexa_core.css"
# web_include_js = "/assets/omnexa_core/js/omnexa_core.js"

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "omnexa_core/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
page_js = {
	"healthcare-pharmacy-desk": "public/js/omnexa_core.js"
	}

# include js in doctype views
doctype_js = {
	"Branch": ["public/js/branch_healthcare_demo.js", "public/js/demo_wizard.js", "public/js/master_data_screens.js"],
	"Company": ["public/js/company_demo_data_hub.js", "public/js/master_data_screens.js"],
	"Activity": "public/js/master_data_screens.js",
	"Event Dead Letter": "public/js/event_dead_letter.js"
	}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "omnexa_core/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# role_home_page = {
# 	"Role": "home_page"
# }

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# Jinja
# ----------

# add methods and filters to jinja environment
jinja = {
	"methods": "omnexa_core.omnexa_core.corporate_identity",
}

# Installation
# ------------

before_install = "omnexa_core.install.before_install"
after_install = "omnexa_core.install.after_install"
before_migrate = "omnexa_core.install.before_migrate"
after_migrate = [
	"omnexa_core.install.after_migrate",
	"omnexa_core.listview_apply.apply_listview_profiles_after_migrate",
]
setup_wizard_requires = ["/assets/omnexa_core/js/omnexa_core_setup_wizard.js"]
setup_wizard_complete = "omnexa_core.install.setup_wizard_create_core_masters"

# Uninstallation
# ------------

# before_uninstall = "omnexa_core.uninstall.before_uninstall"
# after_uninstall = "omnexa_core.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "omnexa_core.utils.before_app_install"
after_app_install = "omnexa_core.install.after_any_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "omnexa_core.utils.before_app_uninstall"
after_app_uninstall = "omnexa_core.orphan_reference_cleanup.after_any_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "omnexa_core.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

# permission_query_conditions = {
# 	"Event": "frappe.desk.doctype.event.event.get_permission_query_conditions",
# }
#
# has_permission = {
# 	"Event": "frappe.desk.doctype.event.event.has_permission",
# }

# DocType Class
# ---------------
# Override standard doctype classes

# override_doctype_class = {
# 	"ToDo": "custom_app.overrides.CustomToDo"
# }

override_doctype_class = {
	"Workspace": "omnexa_core.overrides.workspace.ERPGenexWorkspace",
}

# Document Events
# ---------------
# Hook on document methods and events

# doc_events = {
# 	"*": {
# 		"on_update": "method",
# 		"on_cancel": "method",
# 		"on_trash": "method"
# 	}
# }
doc_events = build_global_doc_event_handlers()
doc_events.setdefault("*", {})
if not doc_events["*"].get("before_validate"):
	doc_events["*"]["before_validate"] = "omnexa_core.omnexa_core.user_context.apply_company_branch_defaults"
elif isinstance(doc_events["*"]["before_validate"], list):
	if "omnexa_core.omnexa_core.user_context.apply_company_branch_defaults" not in doc_events["*"]["before_validate"]:
		doc_events["*"]["before_validate"].insert(
			0, "omnexa_core.omnexa_core.user_context.apply_company_branch_defaults"
		)
elif doc_events["*"]["before_validate"] != "omnexa_core.omnexa_core.user_context.apply_company_branch_defaults":
	doc_events["*"]["before_validate"] = [
		"omnexa_core.omnexa_core.user_context.apply_company_branch_defaults",
		doc_events["*"]["before_validate"],
	]

# Automatic document coding — every empty ``code``/``*_code`` field gets a
# per-DocType series value (before_insert so autoname=field:code works too).
_AUTO_CODE = "omnexa_core.omnexa_core.document_coding.assign_document_codes"


def _append_doc_event(event: str, handler: str) -> None:
	current = doc_events["*"].get(event)
	if isinstance(current, list):
		if handler not in current:
			current.append(handler)
	elif current:
		if current != handler:
			doc_events["*"][event] = [current, handler]
	else:
		doc_events["*"][event] = handler


_append_doc_event("before_validate", _AUTO_CODE)
_append_doc_event("before_insert", _AUTO_CODE)

# Static/system activities (is_system=1) express apps — they are settings-only.
# Block them from operational document saves outside activity admin screens.
_ACTIVITY_VALIDATE = "omnexa_core.omnexa_core.static_activity_guard.validate_activity_fields"
if "validate" not in doc_events["*"]:
	doc_events["*"]["validate"] = _ACTIVITY_VALIDATE
elif isinstance(doc_events["*"]["validate"], list):
	if _ACTIVITY_VALIDATE not in doc_events["*"]["validate"]:
		doc_events["*"]["validate"].append(_ACTIVITY_VALIDATE)
elif doc_events["*"]["validate"] != _ACTIVITY_VALIDATE:
	doc_events["*"]["validate"] = [doc_events["*"]["validate"], _ACTIVITY_VALIDATE]

# Top-bar org scope: pin company/branch/activity from the navbar context on
# interactive form saves, and enforce that every ``activity`` value is
# dynamically assigned to the document's branch/company scope.
_APPEND_PIN = "omnexa_core.omnexa_core.user_context.pin_org_dimensions_from_context"
_APPEND_SCOPE_VALIDATE = "omnexa_core.omnexa_core.user_context.validate_activity_scope"
_append_doc_event("before_validate", _APPEND_PIN)
_append_doc_event("validate", _APPEND_SCOPE_VALIDATE)

# Workspace → screen title map cache invalidation (Workspace / Page titles).
_ws_title_events = doc_events.setdefault("Workspace", {})
for _evt in ("on_update", "on_trash"):
	_handler = "omnexa_core.omnexa_core.workspace_titles.clear_workspace_title_cache"
	_cur = _ws_title_events.get(_evt)
	if isinstance(_cur, list):
		if _handler not in _cur:
			_cur.append(_handler)
	elif _cur:
		if _cur != _handler:
			_ws_title_events[_evt] = [_cur, _handler]
	else:
		_ws_title_events[_evt] = _handler

permission_query_conditions = {
	"*": "omnexa_core.omnexa_core.permissions.global_branch_permission_query_conditions",
	# Hide static/system activities from lists/reports/search — Link-field
	# searches stay unfiltered so Company/Branch settings can still pick them
	# (see static_activity_guard._is_link_search).
	"Activity": "omnexa_core.omnexa_core.static_activity_guard.activity_list_pqc",
	}

_event_overlay_doctypes = [
	"Sales Invoice",
	"Purchase Invoice",
	"Payment Entry",
	"Stock Entry",
	"Delivery Note",
	"Purchase Receipt",
	"Journal Entry",
]

for _dt in _event_overlay_doctypes:
	doc_events.setdefault(_dt, {})
	doc_events[_dt]["before_submit"] = "omnexa_core.omnexa_core.compliance_guard.enforce_global_submit_compliance"
	doc_events[_dt]["on_submit"] = "omnexa_core.omnexa_core.event_dispatcher.on_submit_emit"
	doc_events[_dt]["on_cancel"] = "omnexa_core.omnexa_core.event_dispatcher.on_cancel_emit"

from omnexa_core.omnexa_core.finance_demo.finance_vertical_specs import VERTICAL_BPE_DOCTYPES

for _bpe_dt in VERTICAL_BPE_DOCTYPES:
	doc_events.setdefault(_bpe_dt, {})
	doc_events[_bpe_dt]["before_workflow_action"] = (
		"omnexa_core.omnexa_core.finance_demo.finance_vertical_bpe.before_workflow_action"
	)

# Party-master activity scoping: Patient → Healthcare only, Student → Education
# only, everything else resolves to Customer (see omnexa_core.party_scope).
has_permission = {
	# Global single-document org-scope guard (IDOR): PQC covers lists only —
	# this '*' hook denies direct get/read/write on out-of-scope documents.
	"*": "omnexa_core.omnexa_core.org_doc_permission.has_permission_org_scope",
	"Activity": "omnexa_core.omnexa_core.static_activity_guard.has_permission",
	"Healthcare Patient": "omnexa_core.omnexa_core.party_scope.has_permission",
	"Education Student": "omnexa_core.omnexa_core.party_scope.has_permission",
	"Nursery Student": "omnexa_core.omnexa_core.party_scope.has_permission",
}

for _party_dt in ("Healthcare Patient", "Education Student", "Nursery Student"):
	doc_events.setdefault(_party_dt, {})
	doc_events[_party_dt]["validate"] = "omnexa_core.omnexa_core.party_scope.validate_party_scope"

# Custom DocPerm replaces the whole matrix — warn when it drops standard roles.
doc_events.setdefault("Custom DocPerm", {})
doc_events["Custom DocPerm"]["validate"] = "omnexa_core.omnexa_core.custom_docperm_guard.warn_incomplete_custom_docperm"

# Default event subscribers (overlay-safe; can be extended by other apps).
omnexa_core_event_handlers = [
	"omnexa_core.omnexa_core.default_event_handlers.accounting_audit_handler",
	"omnexa_core.omnexa_core.default_event_handlers.inventory_audit_handler",
]

# Scheduled Tasks
# ---------------

scheduler_events = {
	"hourly": [
		"omnexa_core.omnexa_core.event_dispatcher.monitor_event_pipeline",
	],
	"daily": [
		"omnexa_core.erpgenex_scheduler.run_erpgenex_daily_jobs",
		"omnexa_core.omnexa_core.partner_compliance.check_partner_legal_doc_expiry",
	]}

# Testing
# -------

# Testing — global hook for all Omnexa apps on this site
before_tests = "omnexa_core.install.before_tests"

# Overriding Methods
# ------------------------------
override_whitelisted_methods = {
	# Org-context enforcement wraps the link-titles decorator: report_context.run
	# sanitizes Company/Branch/Activity filters, then delegates to
	# query_report_run_with_link_titles which delegates to the stock run.
	"frappe.desk.query_report.run": "omnexa_core.omnexa_core.report_context.run",
	"frappe.desk.query_report.export_query": "omnexa_core.omnexa_core.report_context.export_query",
	"frappe.desk.search.get_link_title": "omnexa_core.omnexa_core.link_titles.get_link_title",
	"frappe.apps.get_apps": "omnexa_core.omnexa_core.app_visibility.get_apps",
	# Some deployments ship with `frappe.sessions.get` not registered as whitelisted.
	# Desk relies on it for boot; we route it to an Omnexa-managed endpoint.
	"frappe.sessions.get": "omnexa_core.session_boot.sessions_get",
	"frappe.desk.desktop.get_workspace_sidebar_items": (
		"omnexa_core.omnexa_core.finance_desktop_sidebar.get_workspace_sidebar_items"
	)}
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "omnexa_core.task.get_dashboard_data"
# }

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
before_request = [
	"omnexa_core.omnexa_core.license_gate.before_request",
	"omnexa_core.omnexa_core.omnexa_mfa_gate.before_request",
	"omnexa_core.omnexa_core.report_defaults.auto_apply_company_branch_report_filters",
	"omnexa_core.omnexa_core.api_permission_gate.check_api_permission",
	"omnexa_core.omnexa_core.dashboard_access_guard.before_request",
]
# after_request = ["omnexa_core.utils.after_request"]

update_website_context = [
	"omnexa_core.omnexa_core.scoped_website_assets.update_website_context",
]

# Job Events
# ----------
# before_job = ["omnexa_core.utils.before_job"]
# after_job = ["omnexa_core.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{}",
# 		"filter_by": "{}",
# 		"redact_fields": ["{}", "{}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{}",
# 		"filter_by": "{}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"omnexa_core.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []

# Fixtures
# ------------
fixtures = [
	{"dt": "Workspace", "dn": "Applications"
	},
	{"dt": "Workspace", "dn": "Industry Solutions"
	},
	{"dt": "Page", "dn": "industry_solutions"
	},
]

# Desk boot: replace legacy product name in Success Action / notes payloads.
boot_session = "omnexa_core.erpgenex_brand.boot_session"


# ---------------------------------------------------------------------------
# Enterprise IAM layer — additive hooks only, zero Frappe modification.
# ---------------------------------------------------------------------------
_IAM_ONLOAD = "omnexa_core.omnexa_core.iam.engine.enforce_field_policies"
_IAM_VALIDATE = "omnexa_core.omnexa_core.iam.engine.validate_field_policies"
_IAM_HP = "omnexa_core.omnexa_core.iam.engine.has_permission"

_append_doc_event("onload", _IAM_ONLOAD)
_append_doc_event("validate", _IAM_VALIDATE)

# has_permission supports a "*" key; IAM Access Exceptions can only deny.
_hp_star = has_permission.get("*")
if _hp_star is None:
	has_permission["*"] = [_IAM_HP]
elif isinstance(_hp_star, list):
	if _IAM_HP not in _hp_star:
		_hp_star.append(_IAM_HP)
elif _hp_star != _IAM_HP:
	has_permission["*"] = [_hp_star, _IAM_HP]

# Session/login audit (supported auth hooks).
on_login = [
	"omnexa_core.omnexa_core.iam.audit_hooks.on_login",
	"omnexa_core.omnexa_core.portal_login_redirect.on_login",
]
on_logout = ["omnexa_core.omnexa_core.iam.audit_hooks.on_logout"]

after_migrate = list(after_migrate) + ["omnexa_core.omnexa_core.iam.install.bootstrap"]

# Invalidate per-request IAM caches whenever policies/exceptions change.
for _iam_dt in ("IAM Access Exception", "IAM Field Policy", "Role", "Has Role"):
	doc_events.setdefault(_iam_dt, {})
	for _ev in ("on_update", "on_trash", "after_insert"):
		_cur = doc_events[_iam_dt].get(_ev)
		_inv = "omnexa_core.omnexa_core.iam.engine.invalidate_iam_caches"
		if _cur is None:
			doc_events[_iam_dt][_ev] = _inv
		elif isinstance(_cur, list):
			if _inv not in _cur:
				_cur.append(_inv)
		elif _cur != _inv:
			doc_events[_iam_dt][_ev] = [_cur, _inv]

# Branch Activity assignment changes must invalidate the activity-scope cache
# used by validate_activity_scope / _activity_on_branch.
for _ev in ("after_insert", "on_update", "on_trash"):
	doc_events.setdefault("Branch Activity", {})
	_cur = doc_events["Branch Activity"].get(_ev)
	_inv = "omnexa_core.omnexa_core.activity_coherence.clear_branch_activity_cache"
	if _cur is None:
		doc_events["Branch Activity"][_ev] = _inv
	elif isinstance(_cur, list):
		if _inv not in _cur:
			_cur.append(_inv)
	elif _cur != _inv:
		doc_events["Branch Activity"][_ev] = [_cur, _inv]
