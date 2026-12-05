# Copyright (c) 2026, Omnexa and contributors
# License: See license.txt

"""UP-7 — Access simulator + mutation APIs + change log tests."""

import frappe
from frappe.tests.utils import FrappeTestCase

from omnexa_core.omnexa_core.access_mgmt import api, change_log
from omnexa_core.omnexa_core.access_mgmt.access_simulator import simulate_user_access
from omnexa_core.omnexa_core.access_mgmt.permission_matrix import build_matrix, user_roles


class TestAccessManagement(FrappeTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		cls.username = "access-test@example.com"
		if not frappe.db.exists("User", cls.username):
			frappe.get_doc(
				{
					"doctype": "User",
					"email": cls.username,
					"first_name": "Access",
					"last_name": "Test",
					"send_welcome_email": 0,
				}
			).insert(ignore_permissions=True)
			frappe.db.commit()

	def test_user_roles_and_matrix(self):
		roles = user_roles(self.username)
		self.assertIn("All", roles)
		matrix = build_matrix(roles=["System Manager"])
		self.assertTrue(matrix)
		row = next((r for r in matrix if r.get("doctype") == "User"), None)
		self.assertIsNotNone(row)
		self.assertEqual(row["perms"]["read"], 1)

	def test_simulate_shape(self):
		res = simulate_user_access(self.username, doctype="ToDo")
		self.assertEqual(res["user"], self.username)
		self.assertIn("roles", res)
		self.assertIn("workspaces", res)
		self.assertIn("ToDo", res["doctypes"])
		self.assertIn("read", res["doctypes"]["ToDo"])

	def test_simulate_nonexistent_user_throws(self):
		with self.assertRaises(frappe.ValidationError):
			simulate_user_access("nobody-xyz@example.com")

	def test_apply_role_template_add(self):
		tpl = frappe.get_all("Role Template", pluck="name")
		self.assertTrue(tpl, "expected seeded role templates")
		code = tpl[0]
		before = set(user_roles(self.username))
		out = api.apply_role_template(self.username, code, mode="add")
		self.assertIn("added", out)
		after = set(user_roles(self.username))
		for role in out["added"]:
			self.assertIn(role, after)
		# change log row written
		self.assertTrue(
			frappe.db.exists(
				"Access Change Log",
				{"target": self.username, "action": "apply_role_template"},
			)
		)

	def test_set_user_roles_add_remove(self):
		role = "Accounts User"
		out = api.set_user_roles(self.username, role, mode="add")
		self.assertIn(role, user_roles(self.username))
		out = api.set_user_roles(self.username, role, mode="remove")
		self.assertNotIn(role, user_roles(self.username))
		self.assertTrue(
			frappe.db.exists(
				"Access Change Log",
				{"target": self.username, "action": "set_user_roles"},
			)
		)

	def test_change_log_append_only_fields(self):
		row = frappe.get_all(
			"Access Change Log",
			filters={"target": self.username},
			fields=["action", "user", "before_json", "after_json"],
			order_by="creation desc",
			limit=1,
		)
		self.assertTrue(row)
		self.assertTrue(row[0].user)
		self.assertTrue(row[0].before_json and row[0].after_json)
