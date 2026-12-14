"""Global Company/Branch/Activity Isolation tests.

Regression-safe: uses ONLY pre-existing fixtures on erpgenex.local.site.
It creates one dedicated test user plus its User Branch Access /
User Scope Assignment rows in setUpClass and removes them in
tearDownClass. No transactional documents are created or modified.

Fixtures relied upon (verified on the target site):
- Companies:  ECF (361 JEs), SM (255 JEs), MH (137 JEs)
- SM branches: SM-HO, SM-SIM-B1, SM-SIM-B2, SM-SIM-B3
- SM-HO Branch Activity: SIM-A1..SIM-A5 ; SM-SIM-B2: SIM-A1..SIM-A3
- Journal Entries: SM-HO+SIM-A5 (in scope), SM-HO+'' (empty activity),
  SM-SIM-B1+SIM-A5 (other branch), ECF (other company)
- Reports with org filters: Trial Balance (company, branch),
  Stock Balance (activity, branch, company), Balance Sheet (company, branch)
- Role 'Accounts User' has Journal Entry DocPerm read+write.
"""

import frappe
from frappe.tests.utils import FrappeTestCase

from omnexa_core.omnexa_core import session_context as sc
from omnexa_core.omnexa_core.branch_access import get_allowed_branches
from omnexa_core.omnexa_core.session_context import get_effective_branch_list
from omnexa_core.tests.test_helpers import clear_privileged_view_context

TEST_USER = "iso-test-user@example.com"
SCOPE_COMPANY = "SM"
SCOPE_BRANCH = "SM-HO"
IN_SCOPE_JE_ACTIVITY = "SIM-A5"
OTHER_BRANCH = "SM-SIM-B1"


def _find_je(company, branch=None, activity=None):
    """Submitted Journal Entry names matching the given org scope."""
    conds = ["company=%s", "docstatus=1"]
    vals = [company]
    if branch is not None:
        conds.append("IFNULL(branch,'')=%s")
        vals.append(branch)
    if activity is not None:
        conds.append("IFNULL(activity,'')=%s")
        vals.append(activity)
    rows = frappe.db.sql(
        "SELECT name FROM `tabJournal Entry` WHERE "
        + " AND ".join(conds)
        + " LIMIT 5",
        vals,
    )
    return [r[0] for r in rows]


class TestGlobalContextIsolation(FrappeTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._cleanup()

        # --- dedicated test user (Accounts User: JE read+write DocPerm) ---
        if not frappe.db.exists("User", TEST_USER):
            frappe.get_doc(
                {
                    "doctype": "User",
                    "email": TEST_USER,
                    "first_name": "Iso",
                    "last_name": "Test",
                    "enabled": 1,
                    "user_type": "System User",
                    "send_welcome_email": 0,
                    "roles": [{"role": "Accounts User"}],
                }
            ).insert(ignore_permissions=True)
        else:
            user = frappe.get_doc("User", TEST_USER)
            user.enabled = 1
            user.save(ignore_permissions=True)

        # --- branch scope: SM / SM-HO only ---
        cls._uba = frappe.get_doc(
            {
                "doctype": "User Branch Access",
                "user": TEST_USER,
                "company": SCOPE_COMPANY,
                "branch": SCOPE_BRANCH,
                "is_default": 1,
            }
        ).insert(ignore_permissions=True)

        # --- per-user org defaults ---
        # ``__default`` carries Company=MH / Branch=MH-HO on this site and
        # ``get_default_company`` consults DefaultValue BEFORE User Branch
        # Access, so the test user needs explicit defaults to land on SM.
        frappe.defaults.set_user_default("company", SCOPE_COMPANY, TEST_USER)
        frappe.defaults.set_user_default("branch", SCOPE_BRANCH, TEST_USER)

        frappe.clear_cache(user=TEST_USER)

    @classmethod
    def tearDownClass(cls):
        try:
            cls._cleanup()
            if frappe.db.exists("User", TEST_USER):
                frappe.db.set_value("User", TEST_USER, "enabled", 0)
        finally:
            super().tearDownClass()

    @classmethod
    def _cleanup(cls):
        for dt in ("User Scope Assignment", "User Branch Access"):
            for r in frappe.get_all(dt, filters={"user": TEST_USER}, pluck="name"):
                frappe.delete_doc(dt, r, ignore_permissions=True, force=True)
        frappe.db.sql(
            "DELETE FROM tabDefaultValue WHERE parent=%s "
            "AND defkey IN ('company','Company','branch','Branch')",
            TEST_USER,
        )
        frappe.clear_cache(user=TEST_USER)

    # ---------- helpers ----------
    def _as_user(self, fn, *a, **kw):
        frappe.set_user(TEST_USER)
        frappe.clear_cache(user=TEST_USER)
        try:
            return fn(*a, **kw)
        finally:
            frappe.set_user("Administrator")
            clear_privileged_view_context()

    def _set_activity_assignment(self, value):
        """Explicit User Scope Assignment narrowing activity to `value`."""
        self._as_admin_cleanup_usa()
        frappe.get_doc(
            {
                "doctype": "User Scope Assignment",
                "user": TEST_USER,
                "dimension": "activity",
                "value": value,
                "status": "Active",
            }
        ).insert(ignore_permissions=True)
        frappe.clear_cache(user=TEST_USER)
        self.addCleanup(self._as_admin_cleanup_usa)

    def _as_admin_cleanup_usa(self):
        for r in frappe.get_all(
            "User Scope Assignment", filters={"user": TEST_USER}, pluck="name"
        ):
            frappe.delete_doc(
                "User Scope Assignment", r, ignore_permissions=True, force=True
            )
        frappe.clear_cache(user=TEST_USER)

    # ---------- A. Company isolation ----------
    def test_a_company_isolation_read(self):
        """SM-scoped user must NOT read an ECF Journal Entry (IDOR)."""
        names = _find_je("ECF")
        self.assertTrue(names, "need ECF JE fixture")
        doc = frappe.get_doc("Journal Entry", names[0])
        can = self._as_user(lambda d: d.has_permission("read"), doc)
        self.assertFalse(can, f"ECF JE {doc.name} readable by SM-scoped user!")

    def test_a_company_scope_resolution(self):
        """Effective company for the test user must be SM only."""

        def _check():
            from omnexa_core.omnexa_core.session_context import (
                get_effective_company,
            )

            return get_effective_company(TEST_USER)

        company = self._as_user(_check)
        self.assertEqual(company, SCOPE_COMPANY)

    # ---------- B. Branch isolation ----------
    def test_b_branch_isolation(self):
        """JE on SM-SIM-B1 must be unreadable for SM-HO-scoped user."""
        names = _find_je(SCOPE_COMPANY, branch=OTHER_BRANCH, activity=IN_SCOPE_JE_ACTIVITY)
        self.assertTrue(names, "need SM-SIM-B1 JE fixture")
        doc = frappe.get_doc("Journal Entry", names[0])
        can = self._as_user(lambda d: d.has_permission("read"), doc)
        self.assertFalse(can, f"SM-SIM-B1 JE {doc.name} readable by SM-HO user!")

    def test_b_same_branch_readable(self):
        """JE on SM-HO with allowed activity must be readable."""
        names = _find_je(
            SCOPE_COMPANY, branch=SCOPE_BRANCH, activity=IN_SCOPE_JE_ACTIVITY
        )
        self.assertTrue(names, "need SM-HO JE fixture")
        doc = frappe.get_doc("Journal Entry", names[0])
        can = self._as_user(lambda d: d.has_permission("read"), doc)
        self.assertTrue(can, f"SM-HO JE {doc.name} should be readable")

    def test_b_allowed_branches(self):
        """get_allowed_branches must return exactly [SM-HO]."""

        def _check():
            return get_allowed_branches(TEST_USER, SCOPE_COMPANY)

        branches = self._as_user(_check)
        self.assertEqual(branches, [SCOPE_BRANCH])

    # ---------- C. Activity isolation ----------
    def test_c_empty_activity_denied(self):
        """JE with empty activity is outside the derived activity scope."""
        names = _find_je(SCOPE_COMPANY, branch=SCOPE_BRANCH, activity="")
        self.assertTrue(names, "need empty-activity JE on SM-HO")
        doc = frappe.get_doc("Journal Entry", names[0])
        can = self._as_user(lambda d: d.has_permission("read"), doc)
        self.assertFalse(can, f"empty-activity JE {doc.name} should be denied")

    def test_c_activity_scope_assignment(self):
        """USA restricting activity to SIM-A1 must deny a SIM-A5 JE on SM-HO."""
        names = _find_je(
            SCOPE_COMPANY, branch=SCOPE_BRANCH, activity=IN_SCOPE_JE_ACTIVITY
        )
        self.assertTrue(names)
        doc = frappe.get_doc("Journal Entry", names[0])
        self._set_activity_assignment("SIM-A1")
        can = self._as_user(lambda d: d.has_permission("read"), doc)
        self.assertFalse(
            can,
            f"SIM-A5 JE {doc.name} readable although activity scope = SIM-A1",
        )

    def test_c_activity_scope_assignment_positive(self):
        """USA allowing SIM-A5 must permit the same JE (control)."""
        names = _find_je(
            SCOPE_COMPANY, branch=SCOPE_BRANCH, activity=IN_SCOPE_JE_ACTIVITY
        )
        self.assertTrue(names)
        doc = frappe.get_doc("Journal Entry", names[0])
        self._set_activity_assignment(IN_SCOPE_JE_ACTIVITY)
        can = self._as_user(lambda d: d.has_permission("read"), doc)
        self.assertTrue(can, f"SIM-A5 JE {doc.name} should be readable")

    # ---------- D. Tamper / IDOR ----------
    def test_d_context_tamper_blocked(self):
        """Non-admin must not change company/branch view context."""

        def _tamper():
            sc.set_view_context(SCOPE_COMPANY, OTHER_BRANCH, None)

        self.assertRaises(Exception, self._as_user, _tamper)

    def test_d_out_of_scope_write_blocked(self):
        """Write permission on an out-of-scope JE must be denied."""
        names = _find_je(SCOPE_COMPANY, branch=OTHER_BRANCH)
        self.assertTrue(names)
        doc = frappe.get_doc("Journal Entry", names[0])
        can = self._as_user(lambda d: d.has_permission("write"), doc)
        self.assertFalse(can, f"write allowed on out-of-scope JE {doc.name}")

    # ---------- E. Backend / API ----------
    def test_e_client_get_blocked(self):
        """frappe.client.get on an ECF JE must raise for SM-scoped user."""
        names = _find_je("ECF")
        self.assertTrue(names)
        name = names[0]

        def _get():
            import frappe.client

            return frappe.client.get(doctype="Journal Entry", name=name)

        self.assertRaises(Exception, self._as_user, _get)

    def test_e_client_get_list_filtered(self):
        """frappe.client.get_list must not leak non-SM Journal Entries."""

        def _list():
            import frappe.client

            return frappe.client.get_list(
                "Journal Entry",
                fields=["name", "company", "branch"],
                limit_page_length=500,
            )

        rows = self._as_user(_list) or []
        bad = [r for r in rows if r.get("company") != SCOPE_COMPANY]
        self.assertEqual(bad, [], f"leaked non-SM rows: {bad[:3]}")

    # ---------- F. Reports ----------
    def test_f_trial_balance_company_pinned(self):
        """_apply_org_scope must overwrite a client-supplied company."""
        from omnexa_core.omnexa_core.report_context import _apply_org_scope

        def _run():
            return _apply_org_scope(
                "Trial Balance",
                {"company": "ECF", "from_date": "2025-01-01", "to_date": "2025-12-31"},
            )

        out = self._as_user(_run)
        self.assertEqual(out.get("company"), SCOPE_COMPANY, f"not pinned: {out}")

    def test_f_stock_balance_org_pinned(self):
        """Stock Balance org filters must be pinned to session scope."""
        from omnexa_core.omnexa_core.report_context import _apply_org_scope

        def _run():
            return _apply_org_scope(
                "Stock Balance", {"company": "ECF", "activity": "COF-MFG"}
            )

        out = self._as_user(_run)
        self.assertEqual(out.get("company"), SCOPE_COMPANY, f"not pinned: {out}")
        self.assertNotEqual(out.get("activity"), "COF-MFG")

    # ---------- sanity ----------
    def test_admin_unrestricted(self):
        """Administrator keeps full read access (regression guard)."""
        names = _find_je("ECF")
        doc = frappe.get_doc("Journal Entry", names[0])
        clear_privileged_view_context()
        self.assertTrue(doc.has_permission("read"))
