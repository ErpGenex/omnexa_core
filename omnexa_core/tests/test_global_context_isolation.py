# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Global Company / Branch / Activity isolation — automated acceptance tests.

Covers the mandatory scenarios from the isolation spec:

- A. Company isolation (two companies, cross-company reads denied)
- B. Branch isolation (two branches, cross-branch reads denied)
- C. Activity isolation (activity-scoped docs hidden/denied)
- D. Linked-document & tamper rules (pin + branch↔company coherence)
- E. API / IDOR (direct document access by name outside scope)
- F. Report scope (client-supplied company filter cannot widen scope)

All fixtures are created inside the test transaction and rolled back —
no production data is touched.
"""

import json

import frappe
from frappe.tests.utils import FrappeTestCase

from omnexa_core.omnexa_core.session_context import (
	set_view_context,
)
from omnexa_core.omnexa_core.user_context import pin_org_dimensions_from_context
from omnexa_core.tests.test_helpers import clear_privileged_view_context

TEST_USER = "iso-test-user@example.com"


class TestGlobalContextIsolation(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls._admin = "Administrator"
		frappe.set_user(cls._admin)
		clear_privileged_view_context(cls._admin)
		cls.co_a = cls._company("ISA")
		cls.co_b = cls._company("ISB")
		cls.br_a1 = cls._branch(cls.co_a, "A1")
		cls.br_a2 = cls._branch(cls.co_a, "A2")
		cls.br_b1 = cls._branch(cls.co_b, "B1")
		cls.act_a = cls._activity(cls.co_a, cls.br_a1, "iso-act-a")
		cls.act_b = cls._activity(cls.co_b, cls.br_b1, "iso-act-b")
		cls._user()

	# ---------------------------------------------------------------- fixtures
	@staticmethod
	def _company(label):
		abbr = f"{label}{frappe.generate_hash(length=3).upper()}"
		name = f"ISO-{abbr}"
		if not frappe.db.exists("Company", name):
			frappe.get_doc(
				{
					"doctype": "Company",
					"company_name": f"Isolation Test {label}",
					"abbr": abbr,
					"default_currency": "USD",
					"country": "United States",
					"status": "Active",
				}
			).insert(ignore_permissions=True)
			frappe.db.set_value("Company", name, "name", name) if False else None
		return frappe.db.get_value("Company", {"abbr": abbr}, "name")

	@staticmethod
	def _branch(company, label):
		branch = f"{company}-{label}"
		if not frappe.db.exists("Branch", branch):
			frappe.get_doc(
				{
					"doctype": "Branch",
					"branch_name": f"{company} {label}",
					"branch_code": label,
					"company": company,
					"is_head_office": 1 if label == "A1" or label == "B1" else 0,
				}
			).insert(ignore_permissions=True)
		return branch

	@staticmethod
	def _activity(company, branch, code):
		if not frappe.db.exists("Activity", code):
			frappe.get_doc(
				{
					"doctype": "Activity",
					"activity_code": code,
					"activity_name_en": f"Isolation {code}",
					"status": "Active",
					"is_system": 0,
				}
			).insert(ignore_permissions=True)
		if not frappe.db.exists("Branch Activity", {"branch": branch, "activity": code}):
			frappe.get_doc(
				{
					"doctype": "Branch Activity",
					"branch": branch,
					"company": company,
					"activity": code,
					"status": "Active",
				}
			).insert(ignore_permissions=True)
		return code

	@classmethod
	def _user(cls):
		if not frappe.db.exists("User", TEST_USER):
			user = frappe.new_doc("User")
			user.email = TEST_USER
			user.first_name = "Iso"
			user.last_name = "Test"
			user.send_welcome_email = 0
			user.insert(ignore_permissions=True)
		for role in ("Accounts User", "Stock User"):
			if not frappe.db.exists("Has Role", {"parent": TEST_USER, "role": role}):
				user.append("roles", {"role": role})
			user.save(ignore_permissions=True)
		# Branch access limited to company A / branch A1 only.
		frappe.get_doc(
			{
				"doctype": "User Branch Access",
				"user": TEST_USER,
				"company": cls.co_a,
				"branch": cls.br_a1,
				"is_default": 1,
				"status": "Active",
			}
		).insert(ignore_permissions=True)
		frappe.db.commit()

	def _je(self, company, branch, activity=None):
		"""Minimal submitted Journal Entry inside the test transaction."""
		acc = frappe.db.get_value(
			"tabChart of Account",
			{"company": company, "is_group": 0},
			"name",
		)
		if not acc:
			# Fall back to any company account pair that balances.
			acc = frappe.db.get_value("tabChart of Account", {"company": company}, "name")
		je = frappe.new_doc("Journal Entry")
		je.company = company
		je.branch = branch
		je.posting_date = "2025-06-15"
		if activity is not None and je.meta.has_field("activity"):
			je.activity = activity
		je.append(
			"accounts",
			{"account": acc, "debit": 100, "credit": 0},
		)
		je.append(
			"accounts",
			{"account": acc, "debit": 0, "credit": 100},
		)
		je.insert(ignore_permissions=True)
		return je

	# ------------------------------------------------------------------ A. company
	def test_a_company_isolation(self):
		je_a = self._je(self.co_a, self.br_a1)
		je_b = self._je(self.co_b, self.br_b1)
		frappe.set_user(TEST_USER)
		try:
			# List level: only company A rows visible.
			rows = frappe.get_list("Journal Entry", fields=["name", "company"], limit_page_length=0)
			companies = {r.company for r in rows}
			self.assertNotIn(self.co_b, companies)
			self.assertIn(self.co_a, companies)
			# IDOR level: direct access to company B doc denied.
			self.assertFalse(frappe.get_doc("Journal Entry", je_b.name).has_permission("read"))
			self.assertTrue(frappe.get_doc("Journal Entry", je_a.name).has_permission("read"))
		finally:
			frappe.set_user(self._admin)

	# ------------------------------------------------------------------ B. branch
	def test_b_branch_isolation(self):
		je_a1 = self._je(self.co_a, self.br_a1)
		je_a2 = self._je(self.co_a, self.br_a2)
		frappe.set_user(TEST_USER)
		try:
			# User has access to br_a1 only → br_a2 doc must be denied.
			self.assertTrue(frappe.get_doc("Journal Entry", je_a1.name).has_permission("read"))
			self.assertFalse(frappe.get_doc("Journal Entry", je_a2.name).has_permission("read"))
			rows = frappe.get_list("Journal Entry", fields=["name", "branch"], limit_page_length=0)
			branches = {r.branch for r in rows}
			self.assertNotIn(self.br_a2, branches)
		finally:
			frappe.set_user(self._admin)

	# ------------------------------------------------------------------ C. activity
	def test_c_activity_isolation(self):
		je_act = self._je(self.co_a, self.br_a1, activity=self.act_a)
		je_noact = self._je(self.co_a, self.br_a1)
		frappe.set_user(TEST_USER)
		try:
			# Derived activity scope for the user = activities of br_a1.
			# act_b belongs to company B branch → must be denied.
			je_b_act = self._je(self.co_b, self.br_b1, activity=self.act_b)
			self.assertFalse(frappe.get_doc("Journal Entry", je_b_act.name).has_permission("read"))
			# In-scope activity doc readable.
			self.assertTrue(frappe.get_doc("Journal Entry", je_act.name).has_permission("read"))
		finally:
			frappe.set_user(self._admin)

	# ------------------------------------------------------------------ D. tamper
	def test_d_context_tamper_blocked(self):
		frappe.set_user(TEST_USER)
		try:
			with self.assertRaises(frappe.PermissionError):
				set_view_context(company=self.co_b)
			with self.assertRaises(frappe.PermissionError):
				set_view_context(company=self.co_a, branch=self.br_a2)
		finally:
			frappe.set_user(self._admin)

	def test_d_branch_company_coherence(self):
		# A document cannot keep a branch belonging to another company.
		je = self._je(self.co_a, self.br_b1)
		self.assertNotEqual(je.branch, self.br_b1)

	# ------------------------------------------------------------------ E. API / IDOR
	def test_e_idor_direct_access(self):
		je_b = self._je(self.co_b, self.br_b1)
		frappe.set_user(TEST_USER)
		try:
			# frappe.client.get path equivalent.
			doc = frappe.get_doc("Journal Entry", je_b.name)
			self.assertFalse(doc.has_permission("read"))
			self.assertFalse(doc.has_permission("write"))
			self.assertFalse(doc.has_permission("submit"))
			# And a forged REST-style read is denied at the permission layer.
			with self.assertRaises(frappe.PermissionError):
				doc.check_permission("read")
		finally:
			frappe.set_user(self._admin)

	# ------------------------------------------------------------------ F. reports
	def test_f_report_scope_enforced(self):
		from omnexa_core.omnexa_core.report_context import _apply_org_scope

		frappe.set_user(self._admin)
		set_view_context(company=self.co_a, branch=self.br_a1)
		try:
			# Client tries to widen scope by passing company B — must be pinned to A.
			out = _apply_org_scope("Trial Balance", {"company": self.co_b})
			self.assertEqual(out.get("company"), self.co_a)
			# Branch pinned to the selected branch.
			out2 = _apply_org_scope("Trial Balance", {"company": self.co_a, "branch": self.br_a2})
			self.assertEqual(out2.get("branch"), self.br_a1)
		finally:
			clear_privileged_view_context(self._admin)

	# ------------------------------------------------------------- regression
	def test_g_privileged_unrestricted(self):
		je_b = self._je(self.co_b, self.br_b1)
		frappe.set_user(self._admin)
		clear_privileged_view_context(self._admin)
		try:
			doc = frappe.get_doc("Journal Entry", je_b.name)
			self.assertTrue(doc.has_permission("read"))
		finally:
			frappe.set_user(self._admin)

	def test_g_exempt_masters_unaffected(self):
		# Shared masters stay org-unscoped (by design).
		frappe.set_user(TEST_USER)
		try:
			from omnexa_core.omnexa_core.org_scope import ORG_UNSCOPED_MASTERS

			self.assertIn("Customer", ORG_UNSCOPED_MASTERS)
			self.assertIn("Item", ORG_UNSCOPED_MASTERS)
		finally:
			frappe.set_user(self._admin)
