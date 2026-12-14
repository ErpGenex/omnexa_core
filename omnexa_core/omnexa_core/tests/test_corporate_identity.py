"""Corporate Document Identity Engine tests.

Validates the GLOBAL CORPORATE DOCUMENT IDENTITY ENGINE:
- per-company identity resolution (Company → Branch)
- brand color / logo / bilingual name handling
- RTL/LTR direction switching
- Letter Head wiring (default letter head delegates to the engine)
- Universal print format template uses the engine
"""

import frappe
from frappe.tests.utils import FrappeTestCase

from omnexa_core.omnexa_core.corporate_identity import (
    CORPORATE_LETTER_HEAD_CONTENT,
    LETTER_HEAD_NAME,
    company_identity,
    corporate_footer,
    corporate_header,
    corporate_lang,
)
from omnexa_core.tests.test_helpers import clear_privileged_view_context


class TestCorporateIdentity(FrappeTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        clear_privileged_view_context()
        cls.company = frappe.db.get_value(
            "Company", {}, "name", order_by="creation asc"
        )

    def test_company_identity_resolves(self):
        ident = company_identity(self.company)
        self.assertEqual(ident["company"], self.company)
        self.assertTrue(ident["display_name"])
        self.assertTrue(ident["brand_primary"].startswith("#"))
        self.assertIn(ident["dir"], ("ltr", "rtl"))

    def test_identity_unknown_company_safe(self):
        ident = company_identity("NO-SUCH-COMPANY-XYZ")
        self.assertEqual(ident["company"], "NO-SUCH-COMPANY-XYZ")
        self.assertEqual(ident["display_name"], "")

    def test_header_contains_identity(self):
        html = corporate_header({"company": self.company})
        ident = company_identity(self.company)
        self.assertIn(ident["display_name"], html)
        self.assertIn(ident["brand_primary"], html)
        self.assertIn('dir="', html)

    def test_footer_contains_legal_and_page_spans(self):
        html = corporate_footer({"company": self.company})
        self.assertIn('class="page"', html)
        self.assertIn('class="topage"', html)
        # timestamp must be rendered server-side (not a Jinja expression)
        self.assertNotIn("{{", html)

    def test_rtl_switch(self):
        frappe.local.lang = "ar"
        try:
            ident = company_identity(self.company)
            self.assertTrue(ident["rtl"])
            self.assertEqual(ident["dir"], "rtl")
            html = corporate_header({"company": self.company})
            self.assertIn('dir="rtl"', html)
        finally:
            frappe.local.lang = "en"

    def test_lang_helper(self):
        frappe.local.lang = "ar"
        try:
            self.assertEqual(corporate_lang(), "ar")
        finally:
            frappe.local.lang = "en"

    def test_default_letter_head_uses_engine(self):
        if not frappe.db.exists("Letter Head", {"letter_head_name": LETTER_HEAD_NAME}):
            self.skipTest("global letter head not installed")
        content = frappe.db.get_value(
            "Letter Head", {"letter_head_name": LETTER_HEAD_NAME}, "content"
        )
        footer = frappe.db.get_value(
            "Letter Head", {"letter_head_name": LETTER_HEAD_NAME}, "footer"
        )
        self.assertEqual(content, CORPORATE_LETTER_HEAD_CONTENT)
        self.assertIn("corporate_footer", footer)

    def test_universal_template_uses_engine(self):
        pf = frappe.db.get_value(
            "Print Format",
            {"name": "Omnexa Universal - Sales Invoice"},
            ["html", "css"],
            as_dict=True,
        )
        if not pf:
            self.skipTest("universal print format not installed")
        self.assertIn("corporate_identity", pf.html)
        self.assertIn("brand_primary", pf.html)
        self.assertIn("footer-html", pf.html)
        self.assertIn("upf-logo", pf.css)

    def test_identity_branch_resolution(self):
        # pick any doc with company+branch on site
        row = frappe.db.sql(
            "SELECT company, branch FROM `tabJournal Entry` "
            "WHERE company IS NOT NULL AND branch IS NOT NULL LIMIT 1"
        )
        if not row:
            self.skipTest("no company+branch fixture")
        company, branch = row[0]
        ident = company_identity(company, branch)
        self.assertEqual(ident["branch"], branch)
        self.assertTrue(ident.get("branch_display") or ident.get("branch_name"))
