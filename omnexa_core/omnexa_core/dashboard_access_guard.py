# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Guard for ``/app/dashboard`` — General Manager dashboard policy.

``/app/dashboard`` is reserved for users holding the explicit
``global_dashboard_access`` flag on their User record. The flag is never
implied by Administrator, System Manager, or any role.

Enforced server-side via ``before_request`` so direct URL access, refreshes,
and deep links are all covered — hiding the link in the UI is not sufficient.
Guests are redirected to login; authenticated users without the grant are
redirected to ``/app`` with an access-request message.
"""

from __future__ import annotations

import frappe
from frappe import _

GUARDED_PREFIXES = ("/app/dashboard",)


def _path() -> str:
	request = getattr(frappe.local, "request", None)
	if request is None:
		return ""
	return (request.path or "").rstrip("/") or "/"


def has_global_dashboard_access(user: str | None = None) -> bool:
	"""True only when the User record carries the explicit grant."""
	user = user or frappe.session.user
	if not user or user == "Guest":
		return False
	return bool(
		frappe.db.get_value("User", user, "global_dashboard_access")
	)


def before_request() -> None:
	path = _path()
	if not any(path == p or path.startswith(p + "/") for p in GUARDED_PREFIXES):
		return

	if frappe.session.user == "Guest":
		# Let Frappe's normal login redirect handle guests.
		return

	if has_global_dashboard_access():
		return

	frappe.local.flags.ignore_permissions = False
	frappe.respond_as_web_page(
		_("Access Denied"),
		_(
			"The General Manager dashboard requires the explicit "
			"'Global Dashboard Access' permission. Please request access "
			"from your system administrator."
		),
		http_status_code=403,
	)
