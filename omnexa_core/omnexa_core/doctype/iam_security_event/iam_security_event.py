# Copyright (c) 2026, Omnexa and contributors
# License: See license.txt

import frappe
from frappe.model.document import Document


class IAMSecurityEvent(Document):
	def validate(self):
		if not self.is_new():
			frappe.throw("Security events are append-only and cannot be modified.",
							frappe.PermissionError)

	def on_trash(self):
		frappe.throw("Security events cannot be deleted.", frappe.PermissionError)
