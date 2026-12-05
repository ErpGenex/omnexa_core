# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class Activity(Document):
	def validate(self):
		self._validate_code()

	def _validate_code(self):
		if self.activity_code:
			self.activity_code = self.activity_code.strip().lower().replace(" ", "_")

	def on_trash(self):
		if self.is_system:
			frappe.throw(_("System activities cannot be deleted."), title=_("Not Allowed"))
