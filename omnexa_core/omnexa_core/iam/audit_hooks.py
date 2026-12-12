# Copyright (c) 2026, Omnexa and contributors
# License: See license.txt

"""Login/logout security audit hooks (supported frappe auth hooks)."""

import frappe

from omnexa_core.omnexa_core.iam import engine


def on_login(login_manager=None):
	try:
		user = getattr(login_manager, "user", None) or frappe.session.user
		engine.log_security_event("Login", user=user, result="Success")
	except Exception:
		pass


def on_logout(login_manager=None):
	try:
		user = getattr(login_manager, "user", None) or frappe.session.user
		engine.log_security_event("Logout", user=user, result="Success")
	except Exception:
		pass
