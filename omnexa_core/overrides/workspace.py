import frappe
from frappe.desk.doctype.workspace.workspace import Workspace
import frappe.desk.doctype.workspace.workspace as workspace_module


class ERPGenexWorkspace(Workspace):
	"""Workspace subclass for ERPGenex.

	The official ERPGenex home workspace is intentionally named "Dashboard".
	Frappe's ``validate_route_conflict`` rejects that name because the unused
	core DocType "Dashboard" owns the same ``/app/dashboard`` slug. During
	``bench migrate`` the check is already skipped (``frappe.flags.in_migrate``);
	this override extends the same exemption to regular saves so the workspace
	can be edited from the desk without a NameError.
	"""

	def validate(self):
		if self.name != "Dashboard":
			return super().validate()

		original = workspace_module.validate_route_conflict
		workspace_module.validate_route_conflict = lambda *args, **kwargs: None
		try:
			super().validate()
		finally:
			workspace_module.validate_route_conflict = original
