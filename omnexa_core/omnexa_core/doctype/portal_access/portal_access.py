# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

import frappe
from frappe.model.document import Document
from frappe import _


class PortalAccess(Document):
	def validate(self):
		if not self.role and not self.user:
			frappe.throw(_("A portal binding requires a Role or a User."))
		if self.is_default:
			# Only one default binding per (portal, principal kind)
			filters = {"portal": self.portal, "is_default": 1, "name": ["!=", self.name or "new"]}
			if self.user:
				filters["user"] = self.user
				filters["role"] = ["is", "not set"]
			else:
				filters["role"] = self.role
				filters["user"] = ["is", "not set"]
			if frappe.db.exists("Portal Access", filters):
				frappe.throw(_("Another default binding already exists for this portal and principal."))
