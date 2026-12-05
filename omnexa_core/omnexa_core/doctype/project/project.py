# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate


class Project(Document):
	def validate(self):
		if self.project_code:
			self.project_code = self.project_code.strip()
		if self.start_date and self.end_date and getdate(self.start_date) > getdate(self.end_date):
			frappe.throw(_("End Date cannot be before Start Date."), title=_("Validation"))

	def on_trash(self):
		try:
			if frappe.get_meta("Project Contract").has_field("project"):
				linked = frappe.db.count("Project Contract", {"project": self.name})
				if linked:
					frappe.throw(
						_("Project is linked to {0} Project Contract(s).").format(linked),
						title=_("Not Allowed"),
					)
		except frappe.DoesNotExistError:
			pass
