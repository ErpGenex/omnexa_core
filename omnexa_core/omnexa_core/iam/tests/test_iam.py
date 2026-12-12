# Copyright (c) 2026, Omnexa and contributors
# License: See license.txt

"""IAM engine tests — security-critical paths."""

import frappe
from frappe.tests.utils import FrappeTestCase

from omnexa_core.omnexa_core.iam import engine

TEST_EMAIL = "iam-engine-test@example.com"


class TestIAMEngine(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		if not frappe.db.exists("User", TEST_EMAIL):
			u = frappe.get_doc({
				"doctype": "User", "email": TEST_EMAIL,
				"first_name": "IAM", "last_name": "EngineTest",
				"send_welcome_email": 0, "user_type": "System User"})
			u.insert(ignore_permissions=True)
			frappe.db.commit()

	@classmethod
	def tearDownClass(cls):
		try:
			for d in ("IAM Access Exception", "IAM Field Policy"):
				for r in frappe.get_all(d, filters={"user": TEST_EMAIL}):
					frappe.delete_doc(d, r.name, ignore_permissions=True, force=True)
			for r in frappe.get_all("IAM Field Policy", filters={"policy_name": "iam-test-hide"}):
				frappe.delete_doc("IAM Field Policy", r.name, ignore_permissions=True, force=True)
			frappe.db.sql("delete from `tabIAM Security Event` where user=%s", TEST_EMAIL)
			if frappe.db.exists("User", TEST_EMAIL):
				frappe.delete_doc("User", TEST_EMAIL, ignore_permissions=True, force=True)
			frappe.db.commit()
		except Exception:
			pass
		super().tearDownClass()

	def test_suspend_disables_login_and_records_event(self):
		engine.set_user_lifecycle(TEST_EMAIL, "Suspended", reason="test")
		self.assertEqual(frappe.db.get_value("User", TEST_EMAIL, "enabled"), 0)
		self.assertEqual(frappe.db.get_value("User", TEST_EMAIL, "iam_status"), "Suspended")
		self.assertTrue(frappe.db.exists("IAM Security Event",
										 {"user": TEST_EMAIL, "event_type": "Suspended"}))
		engine.set_user_lifecycle(TEST_EMAIL, "Active")
		self.assertEqual(frappe.db.get_value("User", TEST_EMAIL, "enabled"), 1)

	def test_access_exception_deny_blocks_read(self):
		exc = frappe.get_doc({
			"doctype": "IAM Access Exception",
			"exception_name": "test deny", "user": TEST_EMAIL,
			"target_doctype": "Sales Invoice", "permission": "Read",
			"effect": "Deny", "reason": "test", "is_active": 1})
		exc.insert(ignore_permissions=True)
		frappe.db.commit()
		si = frappe.db.get_value("Sales Invoice", {"docstatus": ["<", 2]}, "name")
		if not si:
			self.skipTest("no sales invoice")
		doc = frappe.get_doc("Sales Invoice", si)
		self.assertFalse(engine.has_permission(doc=doc, ptype="read", user=TEST_EMAIL))
		# write not covered by exception -> defer (None)
		self.assertIsNone(engine.has_permission(doc=doc, ptype="write", user=TEST_EMAIL))
		frappe.delete_doc("IAM Access Exception", exc.name, ignore_permissions=True, force=True)
		frappe.db.commit()

	def test_field_policy_masks_field(self):
		fp = frappe.get_doc({
			"doctype": "IAM Field Policy",
			"policy_name": "iam-test-hide", "user": TEST_EMAIL,
			"target_doctype": "Sales Invoice", "fieldname": "grand_total",
			"action": "Hide", "is_active": 1})
		fp.insert(ignore_permissions=True)
		frappe.db.commit()
		self.assertIn("grand_total", engine.masked_fields_for(user=TEST_EMAIL, doctype="Sales Invoice"))
		self.assertTrue(engine.field_policy_denies_write(user=TEST_EMAIL, doctype="Sales Invoice", fieldname="grand_total"))
		frappe.delete_doc("IAM Field Policy", fp.name, ignore_permissions=True, force=True)
		frappe.db.commit()

	def test_security_event_append_only(self):
		name = engine.log_security_event("Other", user=TEST_EMAIL, reason="append-only test")
		self.assertTrue(name)
		doc = frappe.get_doc("IAM Security Event", name)
		with self.assertRaises(frappe.PermissionError):
			doc.reason = "tamper"
			doc.save(ignore_permissions=True)

	def test_last_super_admin_guard(self):
		# Omnexa Super Admin / System Manager holders must not be removable if last.
		admins = frappe.get_all("Has Role", filters={"role": ["in", list(engine.SUPER_ADMIN_ROLES)], "parenttype": "User"}, pluck="parent")
		admins = [a for a in set(admins) if a != "Administrator" and frappe.db.get_value("User", a, "enabled")]
		if len(admins) <= 1 and admins:
			with self.assertRaises(frappe.PermissionError):
				engine.set_user_lifecycle(admins[0], "Suspended", reason="guard test")
		else:
			self.skipTest("multiple super admins present")
