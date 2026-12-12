# Copyright (c) 2026, Omnexa and contributors
# License: See license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint


class RoleTemplate(Document):
	def validate(self):
		# Any save outside the seed routine marks the template as
		# customer-customized so future seed upgrades never silently
		# overwrite administrator edits.
		if not self.is_new() and not getattr(frappe.flags, "iam_template_seed", False):
			self.customized = 1
		if not self.roles:
			frappe.throw(_("At least one role is required."), title=_("Role Template"))
		seen = set()
		for r in self.permissions:
			key = (r.target_doctype, cint(r.permlevel or 0))
			if key in seen:
				frappe.throw(
					_("Duplicate permission row for {0} (perm level {1}).").format(r.target_doctype, r.permlevel or 0),
					title=_("Role Template"),
				)
			seen.add(key)

	def on_trash(self):
		if self.is_system:
			frappe.throw(_("System templates cannot be deleted."), title=_("Role Template"))
