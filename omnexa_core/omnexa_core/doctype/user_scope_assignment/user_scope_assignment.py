# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, today

_DIMENSION_DOCTYPE = {
	"activity": "Activity",
	"project": "Project",
	"warehouse": "Warehouse",
	"cost_center": "Cost Center",
}


class UserScopeAssignment(Document):
	def validate(self):
		self._validate_value_exists()
		self._validate_dates()
		self._validate_unique()

	def _validate_value_exists(self):
		dt = _DIMENSION_DOCTYPE.get(self.dimension)
		if not dt:
			frappe.throw(_("Invalid dimension {0}.").format(self.dimension), title=_("Validation"))
		if not frappe.db.exists(dt, self.value):
			frappe.throw(
				_("{0} '{1}' does not exist.").format(dt, self.value),
				title=_("Validation"),
			)

	def _validate_dates(self):
		if self.effective_from and self.effective_to and self.effective_to < self.effective_from:
			frappe.throw(_("Effective To cannot be before Effective From."), title=_("Validation"))

	def _validate_unique(self):
		filters = {
			"user": self.user,
			"dimension": self.dimension,
			"value": self.value,
			"status": "Active",
		}
		dupe = frappe.db.exists("User Scope Assignment", filters)
		if dupe and (self.is_new() or dupe != self.name):
			frappe.throw(
				_("An active assignment for this user/dimension/value already exists."),
				title=_("Duplicate"),
			)
