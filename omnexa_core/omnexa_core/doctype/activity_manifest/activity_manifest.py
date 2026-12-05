# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

import json

import frappe
from frappe import _
from frappe.model.document import Document


class ActivityManifest(Document):
	def validate(self):
		self._validate_app_installed()
		self._validate_manifest_json()

	def _validate_app_installed(self):
		if self.app_slug not in frappe.get_installed_apps():
			frappe.throw(
				_("App {0} is not installed on this site.").format(self.app_slug),
				title=_("Validation"),
			)

	def _validate_manifest_json(self):
		if not self.manifest_json:
			return
		try:
			json.loads(self.manifest_json)
		except ValueError:
			frappe.throw(_("Manifest JSON is not valid JSON."), title=_("Validation"))
