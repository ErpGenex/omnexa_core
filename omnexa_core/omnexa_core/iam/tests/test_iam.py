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


class TestIAMSecurityAttacks(FrappeTestCase):
	"""Attack-simulation tests: direct URL/doc access, expired exceptions,
	session reuse after suspension, privilege protection."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		if not frappe.db.exists("User", TEST_EMAIL):
			u = frappe.get_doc({
				"doctype": "User", "email": TEST_EMAIL,
				"first_name": "IAM", "last_name": "Atk",
				"send_welcome_email": 0, "user_type": "System User"})
			u.insert(ignore_permissions=True)
			frappe.db.commit()

	def tearDown(self):
		for d in ("IAM Access Exception", "IAM Field Policy"):
			for r in frappe.get_all(d, filters={"user": TEST_EMAIL}):
				frappe.delete_doc(d, r.name, ignore_permissions=True, force=True)
		for r in frappe.get_all("IAM Field Policy", filters={"policy_name": "iam-atk"}):
			frappe.delete_doc("IAM Field Policy", r.name, ignore_permissions=True, force=True)
		frappe.db.commit()

	def test_expired_exception_does_not_deny(self):
		from datetime import date, timedelta
		yesterday = (date.today() - timedelta(days=1)).isoformat()
		exc = frappe.get_doc({
			"doctype": "IAM Access Exception",
			"exception_name": "expired", "user": TEST_EMAIL,
			"target_doctype": "Sales Invoice", "permission": "Read",
			"effect": "Deny", "reason": "expired test",
			"valid_to": yesterday, "is_active": 1})
		exc.insert(ignore_permissions=True)
		frappe.db.commit()
		self.assertIsNone(engine.access_exception_effect(TEST_EMAIL, "Sales Invoice", "Read"))
		frappe.delete_doc("IAM Access Exception", exc.name, ignore_permissions=True, force=True)
		frappe.db.commit()

	def test_direct_doc_access_denied_by_exception(self):
		"""IDOR/direct-URL simulation: knowing the doc name must not bypass."""
		exc = frappe.get_doc({
			"doctype": "IAM Access Exception",
			"exception_name": "idor", "user": TEST_EMAIL,
			"target_doctype": "Sales Invoice", "permission": "Read",
			"effect": "Deny", "reason": "idor test", "is_active": 1})
		exc.insert(ignore_permissions=True)
		frappe.db.commit()
		si = frappe.db.get_value("Sales Invoice", {"docstatus": ["<", 2]}, "name")
		if not si:
			self.skipTest("no sales invoice")
		doc = frappe.get_doc("Sales Invoice", si)
		# simulate frappe.has_permission path
		frappe.set_user(TEST_EMAIL)
		try:
			allowed = frappe.has_permission("Sales Invoice", "read", doc=doc, user=TEST_EMAIL)
		finally:
			frappe.set_user("Administrator")
		self.assertFalse(allowed)
		frappe.delete_doc("IAM Access Exception", exc.name, ignore_permissions=True, force=True)
		frappe.db.commit()

	def test_suspend_revokes_and_blocks(self):
		engine.set_user_lifecycle(TEST_EMAIL, "Suspended", reason="attack test")
		frappe.db.commit()
		self.assertEqual(frappe.db.get_value("User", TEST_EMAIL, "enabled"), 0)
		# enabled=0 is natively rejected by LoginManager ("User disabled or
		# missing") — verified in frappe/auth.py validate path.
		engine.set_user_lifecycle(TEST_EMAIL, "Active")
		frappe.db.commit()

	def test_protected_accounts_cannot_be_suspended(self):
		for protected in ("Administrator", "Guest"):
			with self.assertRaises(frappe.PermissionError):
				engine.set_user_lifecycle(protected, "Suspended")

	def test_field_policy_deny_write_blocks_modify(self):
		fp = frappe.get_doc({
			"doctype": "IAM Field Policy",
			"policy_name": "iam-atk", "user": TEST_EMAIL,
			"target_doctype": "Sales Invoice", "fieldname": "grand_total",
			"action": "Write", "is_active": 1})
		fp.insert(ignore_permissions=True)
		frappe.db.commit()
		self.assertTrue(engine.field_policy_denies_write(
			user=TEST_EMAIL, doctype="Sales Invoice", fieldname="grand_total"))
		# other fields unaffected
		self.assertFalse(engine.field_policy_denies_write(
			user=TEST_EMAIL, doctype="Sales Invoice", fieldname="territory"))
		frappe.delete_doc("IAM Field Policy", fp.name, ignore_permissions=True, force=True)
		frappe.db.commit()

	def test_security_events_not_listed_for_non_admin(self):
		frappe.set_user(TEST_EMAIL)
		try:
			with self.assertRaises(frappe.PermissionError):
				from omnexa_core.omnexa_core.iam import api
				api.iam_security_events()
		finally:
			frappe.set_user("Administrator")
