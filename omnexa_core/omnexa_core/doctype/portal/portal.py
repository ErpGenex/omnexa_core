# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

import re

import frappe
from frappe.model.document import Document
from frappe import _


class Portal(Document):
	def validate(self):
		self.portal_id = (self.portal_id or "").strip().lower()
		self.route = self._slugify(self.route or self.portal_id)
		if self.status == "Published" and not self.route:
			frappe.throw(_("A published portal requires a route."))

	def _slugify(self, value: str) -> str:
		slug = re.sub(r"[^a-z0-9]+", "-", (value or "").strip().lower()).strip("-")
		return slug

	def on_update(self):
		# Bump version on meaningful config change is handled by track_changes;
		# publish snapshotting lands with Portal Studio (P5).
		pass
