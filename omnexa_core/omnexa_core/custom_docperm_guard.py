# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Guard rail for ``Custom DocPerm``.

A Custom DocPerm row set *replaces* the standard DocPerm matrix for that
DocType+permlevel — roles absent from the custom set silently lose all
access (this is what hid the Add button on Sales/Purchase Invoice).

This ``validate`` hook does not block; it warns the admin, at save time,
exactly which roles the custom matrix is about to drop compared to the
standard matrix.
"""

from __future__ import annotations

import frappe
from frappe import _

#: Roles that legitimately never need explicit DocPerm rows.
_IGNORED_ROLES = {"All", "Guest", "Website User", "Administrator"}


def _roles_with_custom_perm(parent: str, permlevel: int) -> set[str]:
	return set(
		frappe.get_all(
			"Custom DocPerm",
			filters={"parent": parent, "permlevel": permlevel},
			pluck="role",
		)
	)


def _roles_with_standard_perm(parent: str, permlevel: int) -> set[str]:
	return set(
		frappe.get_all(
			"DocPerm",
			filters={"parent": parent, "permlevel": permlevel},
			pluck="role",
		)
	)


def warn_incomplete_custom_docperm(doc, method=None) -> None:
	"""``validate`` hook — warn when the custom matrix drops standard roles."""
	parent = getattr(doc, "parent", None)
	if not parent or not frappe.db.exists("DocType", parent):
		return
	permlevel = doc.permlevel or 0

	custom_roles = _roles_with_custom_perm(parent, permlevel)
	# Include the role being saved right now — on first insert the custom
	# set may not be visible to the query inside the same transaction.
	custom_roles.add(doc.role)

	dropped = sorted(
		(r for r in (_roles_with_standard_perm(parent, permlevel) - custom_roles)
		 if r not in _IGNORED_ROLES),
	)
	if not dropped:
		return

	shown = ", ".join(dropped[:10]) + (f" … (+{len(dropped) - 10})" if len(dropped) > 10 else "")
	frappe.msgprint(
		_("Custom DocPerm on {0} replaces the whole permission matrix for this DocType. "
		  "These roles will lose all access unless you add rows for them: {1}").format(parent, shown),
		indicator="orange",
		alert=True,
		title=_("Incomplete Custom DocPerm"),
	)
