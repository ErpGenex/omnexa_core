# Copyright (c) 2026, Omnexa and contributors
# License: MIT

"""Central API permission gate for whitelisted RPC endpoints.

Runs as a ``before_request`` hook. Resolves ``frappe.local.form_dict.cmd``
(the dotted method path used by ``/api/method/<path>`` and form posts) and
enforces role requirements for sensitive custom-app endpoints that mutate
system state, manage users/roles/licenses, or destroy data.

Scope is deliberately conservative: patterns target unambiguous admin-only
operations. Business functions that merely contain words like "install"
(e.g. ``create_installment_plan``, ``schedule_utility_installation``) are
NOT matched.
"""

from __future__ import annotations

import re

import frappe
from frappe import _

# (regex matched against the function-name segment, required role)
SENSITIVE_METHOD_RULES: list[tuple[re.Pattern, str, str]] = [
	# App/theme install & uninstall
	(re.compile(r"(^|_)(install_app|uninstall_app|install_application|install_theme_runtime_app|uninstall_theme_manager_app|bulk_install_apps|bulk_uninstall_apps|install_app_now|uninstall_app_now|activate_app_license|revoke_app_license)(_|$)"), "System Manager", "app/theme install & license management"),
	# Site data destruction / resets
	(re.compile(r"(^|_)(wipe|purge|reset|enqueue_wipe|enqueue_reset|delete_all|drop_all|truncate)(_|$)"), "System Manager", "destructive data operation"),
	(re.compile(r"(reset_site_admin_password|reset_coa|reset_demo|reset_transactions|reset_and_seed|purge_corrupt_sessions|migrate_dependents)"), "System Manager", "system reset operation"),
	# User / role administration
	(re.compile(r"(^|_)(create_user|set_user_role|set_user_roles|set_user_clinic|add_role|remove_role|update_user_roles)(_|$)"), "System Manager", "user/role administration"),
	# Secrets, licenses, bench internals
	(re.compile(r"(reveal_application_license_key|get_branch_signing_secret|license_key|api_secret|signing_secret)"), "System Manager", "secret/license access"),
	(re.compile(r"(trigger_backup|export_bench|sync_stack|reprocess_dead_letter|force_repair_workspace|force_seed_workspace|debug_workspace_payload)"), "System Manager", "system maintenance operation"),
]

# Methods explicitly public even though they match a sensitive pattern.
ALLOWLIST: set[str] = set()


def _method_name(cmd: str) -> str:
	return cmd.rsplit(".", 1)[-1]


def _is_custom_app_method(cmd: str) -> bool:
	"""Only gate methods that live in Omnexa/ERPGenex custom apps.

	Frappe/ERPNext core endpoints enforce their own permissions. The first
	dotted segment of a whitelisted path is the app package name.
	"""
	first = cmd.split(".")[0]
	apps = frappe.local.conf.get("_api_gate_apps")
	if apps is None:
		apps = [a for a in frappe.get_installed_apps() if a not in ("frappe", "erpnext")]
		frappe.local.conf["_api_gate_apps"] = apps
	return first in apps


def check_api_permission() -> None:
	"""``before_request`` hook entry point."""
	cmd = frappe.local.form_dict.get("cmd")
	if not cmd or not isinstance(cmd, str):
		return
	if cmd in ALLOWLIST:
		return
	if not _is_custom_app_method(cmd):
		return

	name = _method_name(cmd)
	for pattern, role, label in SENSITIVE_METHOD_RULES:
		if pattern.search(name):
			if frappe.session.user == "Administrator":
				return
			if role not in frappe.get_roles(frappe.session.user):
				frappe.throw(
					_("You do not have permission to call {0} ({1}).").format(cmd, label),
					title=_("Not Permitted"),
					exc=frappe.PermissionError,
				)
			return
