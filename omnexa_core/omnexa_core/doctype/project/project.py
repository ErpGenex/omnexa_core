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
		self._validate_activity()
		self._validate_branch_company()

	def _validate_branch_company(self):
		if not (self.branch and self.company):
			return
		branch_company = frappe.db.get_value("Branch", self.branch, "company")
		if branch_company and branch_company != self.company:
			frappe.throw(
				_("Branch {0} belongs to company {1}, not {2}.").format(
					self.branch, branch_company, self.company
				),
				title=_("Validation"),
			)

	def _validate_activity(self):
		if not self.activity:
			if not frappe.flags.get("allow_project_without_activity"):
				frappe.throw(
					_("Activity is required for every project."),
					title=_("Validation"),
				)
			return
		if not frappe.db.exists("Activity", self.activity):
			frappe.throw(_("Activity {0} does not exist.").format(self.activity), title=_("Validation"))
		status = frappe.db.get_value("Activity", self.activity, "status")
		if status and status != "Active":
			frappe.throw(
				_("Activity {0} is not Active.").format(self.activity),
				title=_("Validation"),
			)
		self._validate_activity_branch_scope()

	def _validate_activity_branch_scope(self):
		# Activity must be assigned to the selected branch via Branch Activity.
		if not self.branch:
			return
		if not frappe.db.exists("DocType", "Branch Activity"):
			return
		assigned = frappe.db.get_value(
			"Branch Activity",
			{"company": self.company, "branch": self.branch, "activity": self.activity, "status": "Active"},
			"name",
		)
		if not assigned:
			frappe.throw(
				_("Activity {0} is not assigned to Branch {1} (company {2}). Assign it via Branch Activity first.").format(
					self.activity, self.branch, self.company
				),
				title=_("Validation"),
			)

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
