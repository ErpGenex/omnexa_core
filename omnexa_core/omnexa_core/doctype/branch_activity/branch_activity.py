# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class BranchActivity(Document):
	def validate(self):
		self._validate_branch_company()
		self._validate_activity_active()
		self._validate_unique()
		self._validate_dates()
		self._validate_partners_total()

	def _validate_partners_total(self):
		total = sum((row.share_percent_in_activity or 0) for row in (self.partners or []))
		if total > 100:
			frappe.throw(
				_("Total partner share in this activity cannot exceed 100% (got {0}%).").format(total),
				title=_("Validation"),
			)

	def _validate_branch_company(self):
		branch_company = frappe.db.get_value("Branch", self.branch, "company")
		if not branch_company:
			frappe.throw(_("Selected branch does not exist."), title=_("Validation"))
		if branch_company != self.company:
			frappe.throw(_("Branch must belong to the same company."), title=_("Validation"))

	def _validate_activity_active(self):
		status = frappe.db.get_value("Activity", self.activity, "status")
		if not status:
			frappe.throw(_("Selected activity does not exist."), title=_("Validation"))
		if status == "Retired":
			frappe.throw(_("Cannot assign a retired activity."), title=_("Validation"))

	def _validate_unique(self):
		dupe = frappe.db.exists(
			"Branch Activity",
			{"company": self.company, "branch": self.branch, "activity": self.activity},
		)
		if dupe and (self.is_new() or dupe != self.name):
			frappe.throw(
				_("This activity is already assigned to the selected branch."),
				title=_("Duplicate"),
			)

	def _validate_dates(self):
		if self.effective_from and self.effective_to and self.effective_to < self.effective_from:
			frappe.throw(_("Effective To cannot be before Effective From."), title=_("Validation"))
