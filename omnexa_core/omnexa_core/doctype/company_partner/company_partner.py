# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class CompanyPartner(Document):
	def validate(self):
		self._validate_dates()
		self._validate_duplicate()
		self._validate_share()

	def _validate_dates(self):
		if self.id_issue_date and self.id_expiry and self.id_expiry < self.id_issue_date:
			frappe.throw(_("ID Expiry cannot be before ID Issue Date."), title=_("Validation"))

	def _validate_duplicate(self):
		if not self.id_number:
			return
		dupe = frappe.db.exists(
			"Company Partner",
			{"company": self.company, "id_number": self.id_number},
		)
		if dupe and (self.is_new() or dupe != self.name):
			frappe.throw(
				_("A partner with this ID number already exists for this company."),
				title=_("Duplicate"),
			)

	def _validate_share(self):
		if self.share_percent is not None and not (0 <= self.share_percent <= 100):
			frappe.throw(_("Share % must be between 0 and 100."), title=_("Validation"))
