# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""GLOBAL CORPORATE DOCUMENT IDENTITY ENGINE.

Single source of truth for the corporate header/footer printed on every
transaction document and report.  Identity is resolved per
``Company → Branch`` from the top-bar context stamped on the document —
never hard-coded per report or per app.

Jinja-callable globals (registered via the ``jinja`` hook in
``omnexa_core/hooks.py``):

- ``corporate_header(doc)``  → header HTML for Letter Head / print formats
- ``corporate_footer(doc)``  → footer HTML
- ``corporate_identity(doc)``→ resolved identity dict (for custom formats)
- ``corporate_lang()``       → active language code ('ar' → RTL)

All functions degrade gracefully: missing logo/address/color fields fall
back to sane defaults so printing never breaks on sparse company data.
"""

from __future__ import annotations

import frappe
from frappe import _

DEFAULT_PRIMARY = "#0F3D75"
DEFAULT_SECONDARY = "#1a5a9e"
MUTED = "#5A6B85"
BORDER = "#D9E1EC"

_RTL_LANGS = {"ar", "he", "fa", "ur"}


def corporate_lang() -> str:
    """Active content language for the current render/print request."""
    return (getattr(frappe.local, "lang", None) or "en").split("-")[0].lower()


def _is_rtl(lang: str | None = None) -> bool:
    return (lang or corporate_lang()) in _RTL_LANGS


def _clean(value) -> str:
    return (str(value).strip() if value is not None else "")


def _esc(value) -> str:
    import html as _html

    return _html.escape(_clean(value), quote=True)


def _img_url(field_value: str | None) -> str | None:
    """Resolve an Attach Image field to an absolute URL usable by wkhtmltopdf."""
    value = _clean(field_value)
    if not value:
        return None
    try:
        if value.startswith("http://") or value.startswith("https://"):
            return value
        # Attach Image stores a site-relative file URL (/files/... or
        # /private/files/...) — make it absolute for the PDF renderer.
        return frappe.utils.get_url(value)
    except Exception:
        return None


def company_identity(company: str | None, branch: str | None = None, lang: str | None = None) -> dict:
    """Resolve the printable corporate identity for a company (+ optional branch)."""
    lang = lang or corporate_lang()
    rtl = _is_rtl(lang)
    ident = {
        "company": company or "",
        "branch": branch or "",
        "lang": lang,
        "rtl": rtl,
        "dir": "rtl" if rtl else "ltr",
        "name": "",
        "name_ar": "",
        "display_name": "",
        "abbr": "",
        "logo_url": None,
        "brand_primary": DEFAULT_PRIMARY,
        "brand_secondary": DEFAULT_SECONDARY,
        "address": "",
        "city": "",
        "zip_code": "",
        "country": "",
        "phone": "",
        "email": "",
        "website": "",
        "tax_id": "",
        "cr_number": "",
        "currency": "",
        "branch_name": "",
        "branch_name_ar": "",
        "branch_address": "",
        "branch_phone": "",
        "branch_email": "",
        "is_head_office": 0,
    }
    if not company or not frappe.db.exists("Company", company):
        return ident

    fields = [
        "company_name", "company_name_ar", "trade_name", "abbr",
        "company_logo", "logo_ar", "logo_en",
        "brand_primary_color", "brand_secondary_color",
        "address_line", "city", "state", "zip_code", "country",
        "phone", "phone_2", "email", "website",
        "tax_id", "tax_registration_number", "cr_number", "rin",
        "default_currency", "default_language",
    ]
    co = frappe.db.get_value("Company", company, fields, as_dict=True) or frappe._dict()

    ident["name"] = _clean(co.get("company_name"))
    ident["name_ar"] = _clean(co.get("company_name_ar"))
    ident["abbr"] = _clean(co.get("abbr"))
    ident["display_name"] = (
        (ident["name_ar"] or ident["name"]) if rtl else (ident["name"] or ident["name_ar"])
    ) or ident["abbr"]
    # Logo: language-specific variant preferred, then generic company_logo.
    logo_field = "logo_ar" if rtl else "logo_en"
    ident["logo_url"] = _img_url(co.get(logo_field)) or _img_url(co.get("company_logo"))

    ident["brand_primary"] = _clean(co.get("brand_primary_color")) or DEFAULT_PRIMARY
    ident["brand_secondary"] = _clean(co.get("brand_secondary_color")) or DEFAULT_SECONDARY

    addr_parts = [
        _clean(co.get("address_line")),
        _clean(co.get("city")),
        _clean(co.get("state")),
        _clean(co.get("zip_code")),
        _clean(co.get("country")),
    ]
    ident["address"] = ", ".join(p for p in addr_parts if p)
    ident["city"] = _clean(co.get("city"))
    ident["zip_code"] = _clean(co.get("zip_code"))
    ident["country"] = _clean(co.get("country"))
    ident["phone"] = _clean(co.get("phone")) or _clean(co.get("phone_2"))
    ident["email"] = _clean(co.get("email"))
    ident["website"] = _clean(co.get("website"))
    ident["tax_id"] = _clean(co.get("tax_registration_number")) or _clean(co.get("tax_id")) or _clean(co.get("rin"))
    ident["cr_number"] = _clean(co.get("cr_number"))
    ident["currency"] = _clean(co.get("default_currency"))

    if branch and frappe.db.exists("Branch", branch):
        bfields = ["branch_name", "branch_name_ar", "address_line", "city", "phone", "email", "is_head_office"]
        br = frappe.db.get_value("Branch", branch, bfields, as_dict=True) or frappe._dict()
        ident["branch"] = branch
        ident["branch_name"] = _clean(br.get("branch_name"))
        ident["branch_name_ar"] = _clean(br.get("branch_name_ar"))
        ident["branch_display"] = (
            (ident["branch_name_ar"] or ident["branch_name"]) if rtl else (ident["branch_name"] or ident["branch_name_ar"])
        )
        ident["branch_address"] = ", ".join(
            p for p in [_clean(br.get("address_line")), _clean(br.get("city"))] if p
        )
        ident["branch_phone"] = _clean(br.get("phone"))
        ident["branch_email"] = _clean(br.get("email"))
        ident["is_head_office"] = int(br.get("is_head_office") or 0)
    return ident


def _doc_company_branch(doc) -> tuple[str | None, str | None]:
    """doc may be a Document or a plain dict (letter-head render context)."""
    if isinstance(doc, dict):
        return doc.get("company"), doc.get("branch")
    return getattr(doc, "company", None), getattr(doc, "branch", None)


def corporate_identity(doc=None) -> dict:
    """Jinja global: resolved identity for the document being printed."""
    company, branch = _doc_company_branch(doc) if doc is not None else (None, None)
    # Fall back to the session/top-bar context when the doc carries none
    # (e.g. report printouts that are not tied to a single transaction).
    if not company:
        try:
            from omnexa_core.omnexa_core.session_context import get_view_context

            ctx = get_view_context() or {}
            company = ctx.get("company")
            branch = branch or ctx.get("branch")
        except Exception:
            pass
    return company_identity(company, branch)


# ---------------------------------------------------------------------------
# Header / Footer renderers (return safe HTML; autoescape is off in print Jinja)
# ---------------------------------------------------------------------------

def _contact_bits(ident: dict) -> list[str]:
    bits = []
    if ident["phone"]:
        bits.append(_esc(ident["phone"]))
    if ident["email"]:
        bits.append(_esc(ident["email"]))
    if ident["website"]:
        bits.append(_esc(ident["website"]))
    return bits


def _tax_bits(ident: dict) -> list[str]:
    bits = []
    if ident["tax_id"]:
        bits.append(f"{_('Tax ID')}: {_esc(ident['tax_id'])}")
    if ident["cr_number"]:
        bits.append(f"{_('CR')}: {_esc(ident['cr_number'])}")
    if ident["currency"]:
        bits.append(_esc(ident["currency"]))
    return bits


def corporate_header(doc=None) -> str:
    """Professional 3-zone corporate header (logo+name | doc meta slot | contact).

    The middle zone intentionally stays light — the print format / report
    injects its own title block there; this header carries identity only.
    """
    ident = corporate_identity(doc)
    rtl = ident["rtl"]
    primary = _esc(ident["brand_primary"])
    lang_attr = f'lang="{_esc(ident["lang"])}" dir="{ident["dir"]}"'

    logo_html = ""
    if ident["logo_url"]:
        logo_html = (
            f'<img src="{_esc(ident["logo_url"])}" alt="{_esc(ident["display_name"])}" '
            f'style="max-height:52px; max-width:150px; object-fit:contain;" />'
        )

    name_html = (
        f'<div style="font-size:16px; font-weight:700; color:{primary}; line-height:1.2;">'
        f'{_esc(ident["display_name"])}</div>'
    )
    if ident["name"] and ident["name_ar"] and ident["name"] != ident["name_ar"]:
        secondary = ident["name_ar"] if not rtl else ident["name"]
        name_html += (
            f'<div style="font-size:10px; color:{MUTED};">{_esc(secondary)}</div>'
        )
    if ident["abbr"]:
        name_html += (
            f'<div style="font-size:9px; color:{MUTED}; letter-spacing:.04em;">'
            f'{_esc(ident["abbr"])}</div>'
        )

    contact = _contact_bits(ident)
    contact_html = "<br/>".join(contact) if contact else ""
    tax = _tax_bits(ident)
    tax_html = "<br/>".join(tax) if tax else ""

    left_align = "left" if rtl else "right"
    right_align = "right" if rtl else "left"

    branch_html = ""
    if ident.get("branch_display"):
        branch_html = (
            f'<div style="font-size:9px; color:{MUTED}; margin-top:4px;">'
            f'{_esc(ident["branch_display"])}'
            + (f' — {_esc(ident["branch_address"])}' if ident.get("branch_address") else "")
            + "</div>"
        )

    return f"""
<div {lang_attr} style="width:100%; border-bottom:2px solid {primary}; padding-bottom:8px; margin-bottom:10px;">
  <table style="width:100%; border-collapse:collapse;">
    <tr>
      <td style="width:34%; vertical-align:middle; text-align:{right_align};">
        {logo_html}
        <div style="margin-top:4px;">{name_html}</div>
        {branch_html}
      </td>
      <td style="width:32%; vertical-align:middle; text-align:center;">
        <div style="font-size:9px; color:{MUTED}; letter-spacing:.08em; text-transform:uppercase;">
          {_esc(ident['company'])}
        </div>
      </td>
      <td style="width:34%; vertical-align:middle; text-align:{left_align}; font-size:9px; color:{MUTED}; line-height:1.5;">
        {contact_html}
        {tax_html}
      </td>
    </tr>
  </table>
</div>
"""


def corporate_footer(doc=None) -> str:
    """Corporate footer: legal identity + page numbering + confidentiality."""
    ident = corporate_identity(doc)
    primary = _esc(ident["brand_primary"])
    rtl = ident["rtl"]

    legal_name = ident["name"] or ident["display_name"]
    contact = _contact_bits(ident)
    tax = _tax_bits(ident)

    info_bits = []
    if legal_name:
        info_bits.append(f"<b>{_esc(legal_name)}</b>")
    if ident["address"]:
        info_bits.append(_esc(ident["address"]))
    info_bits += contact
    info_bits += tax
    if ident.get("branch_display") and not ident.get("is_head_office"):
        info_bits.append(_esc(ident["branch_display"]))

    info_html = " &nbsp;|&nbsp; ".join(info_bits)
    printed_at = frappe.utils.now_datetime().strftime("%Y-%m-%d %H:%M")

    page_cell_align = "left" if rtl else "right"
    info_align = "right" if rtl else "left"

    return f"""
<div style="width:100%; border-top:1px solid {BORDER}; padding-top:6px; font-size:8px; color:{MUTED}; direction:{'rtl' if rtl else 'ltr'};">
  <table style="width:100%; border-collapse:collapse;">
    <tr>
      <td style="width:68%; text-align:{info_align}; line-height:1.6;">{info_html}</td>
      <td style="width:32%; text-align:{page_cell_align}; white-space:nowrap;">
        {_('Page')} <span class="page"></span> {_('of')} <span class="topage"></span>
        &nbsp;·&nbsp; {_esc(printed_at)}
      </td>
    </tr>
  </table>
  <div style="text-align:center; margin-top:4px; font-size:7px; opacity:.75;">
    {_('Confidential — for authorized use only')}
  </div>
</div>
"""


# ---------------------------------------------------------------------------
# Letter Head bootstrap — rewrites the shared 'ERPGENEX Global Letter Head'
# content/footer to call this engine, keeping the same DocType name so every
# existing print format keeps working unchanged.
# ---------------------------------------------------------------------------

LETTER_HEAD_NAME = "ERPGENEX Global Letter Head"

CORPORATE_LETTER_HEAD_CONTENT = """{{ corporate_header(doc) }}"""
CORPORATE_LETTER_HEAD_FOOTER = """{{ corporate_footer(doc) }}"""


def ensure_corporate_letter_head() -> str | None:
    """Point the default Letter Head at the corporate identity engine.

    Idempotent — safe to call from patches/after_migrate and from the
    existing ``ensure_global_print_design_system`` bootstrap.
    """
    if not frappe.db.exists("DocType", "Letter Head"):
        return None
    name = frappe.db.get_value("Letter Head", {"letter_head_name": LETTER_HEAD_NAME}, "name")
    if not name:
        return None
    frappe.db.set_value("Letter Head", name, "content", CORPORATE_LETTER_HEAD_CONTENT, update_modified=False)
    frappe.db.set_value("Letter Head", name, "footer", CORPORATE_LETTER_HEAD_FOOTER, update_modified=False)
    frappe.db.set_value("Letter Head", name, "disabled", 0, update_modified=False)
    frappe.db.set_value("Letter Head", name, "is_default", 1, update_modified=False)
    return name
