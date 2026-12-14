"""Global print design system bootstrap for ERPGENEX.

Applies one default Print Style + Print Settings so all modules/reports inherit
consistent print/PDF behavior without per-doctype manual setup.
"""

from __future__ import annotations

import frappe

GLOBAL_PRINT_STYLE_NAME = "ERPGENEX Global Unified"
DEFAULT_PRINT_FORMAT_PREFIX = "ERPGENEX Default - "
GLOBAL_LETTER_HEAD_NAME = "ERPGENEX Global Letter Head"

GLOBAL_PRINT_CSS = """
@page {
	size: A4 portrait;
	margin-top: 20mm;
	margin-right: 12mm;
	margin-bottom: 18mm;
	margin-left: 12mm;
}

html, body {
	font-family: "Inter", "Cairo", "Amiri", "Noto Sans", "Helvetica Neue", Arial, sans-serif;
	font-size: 11px;
	line-height: 1.45;
	color: #1E293B;
	-webkit-print-color-adjust: exact !important;
	print-color-adjust: exact !important;
}

.print-format {
	color: #1E293B;
}

.print-format h1, .print-format h2, .print-format h3, .print-format h4 {
	color: #0F3D75;
	font-weight: 700;
}

.print-format h1 { font-size: 20px; }
.print-format h2 { font-size: 17px; }
.print-format h3 { font-size: 14px; }

.print-format small, .print-format .small, .text-muted {
	color: #5A6B85 !important;
	font-size: 9px;
}

.print-format .table {
	width: 100%;
	border-collapse: separate;
	border-spacing: 0;
	border: 1px solid #D9E1EC;
	border-radius: 8px;
	overflow: hidden;
}

.print-format .table > thead > tr > th {
	background: #F8FAFC;
	color: #0F3D75;
	font-weight: 600;
	border-bottom: 1px solid #D9E1EC;
	padding: 8px 10px;
}

.print-format .table > tbody > tr > td {
	padding: 8px 10px;
	border-top: 1px solid #EDF2F7;
}

.print-format .table > tbody > tr:nth-child(even) > td {
	background: #FBFDFF;
}

.print-format .total-row td,
.print-format .grand-total td {
	font-weight: 700;
	background: #F8FAFC;
}

.print-format hr {
	border: 0;
	border-top: 1px solid #D9E1EC;
	margin: 8px 0 12px;
}

.print-format .text-right { text-align: right !important; }
.print-format .text-left { text-align: left !important; }

.print-format [dir="rtl"], [dir="rtl"] .print-format {
	direction: rtl;
}

.print-format [dir="ltr"], [dir="ltr"] .print-format {
	direction: ltr;
}

/* ERPGENEX financial & inventory report print (v3) */
.erpg-fin-print, .erpg-inv-print {
	direction: rtl;
	font-family: "Cairo", "Amiri", "Inter", "Noto Sans Arabic", Arial, sans-serif;
	color: #1E293B;
}
.erpg-fin-print__banner, .erpg-inv-print__banner {
	display: flex;
	align-items: center;
	gap: 12px;
	background: linear-gradient(135deg, #0F3D75 0%, #1a5a9e 100%);
	color: #fff;
	padding: 14px 18px;
	border-radius: 8px;
	margin-bottom: 14px;
}
.erpg-inv-print__banner {
	background: linear-gradient(135deg, #0d4d3f 0%, #1a7a62 100%);
}
.erpg-fin-print__banner-icon, .erpg-inv-print__banner-icon {
	font-size: 28px;
	line-height: 1;
}
.erpg-fin-print__banner-title, .erpg-inv-print__banner-title {
	font-size: 16px;
	font-weight: 700;
}
.erpg-fin-print__banner-sub, .erpg-inv-print__banner-sub {
	font-size: 10px;
	opacity: 0.9;
	margin-top: 2px;
}
.erpg-fin-print__meta-grid {
	display: grid;
	grid-template-columns: repeat(4, 1fr);
	gap: 8px;
	margin-bottom: 12px;
}
.erpg-fin-print__meta-box {
	border: 1px solid #D9E1EC;
	border-radius: 6px;
	padding: 8px 10px;
	background: #F8FAFC;
}
.erpg-fin-print__meta-label {
	font-size: 8px;
	color: #5A6B85;
	text-transform: uppercase;
	font-weight: 600;
}
.erpg-fin-print__meta-value {
	font-size: 10px;
	font-weight: 600;
	color: #0F3D75;
	margin-top: 2px;
}
.erpg-fin-print__subtitle {
	font-size: 10px;
	color: #5A6B85;
	margin-bottom: 10px;
	padding: 6px 10px;
	background: #FFFBEB;
	border: 1px solid #FDE68A;
	border-radius: 4px;
}
.erpg-fin-print__table, .erpg-inv-print__table {
	width: 100%;
	border-collapse: collapse;
	font-size: 9px;
}
.erpg-fin-print__table thead th, .erpg-inv-print__table thead th {
	background: #0F3D75 !important;
	color: #fff !important;
	font-weight: 600;
	padding: 7px 8px;
	border: 1px solid #0a2d57;
}
.erpg-inv-print__table thead th {
	background: #0d4d3f !important;
	border-color: #0a3d32;
}
.erpg-fin-print__th-num, .erpg-fin-print__td-num {
	width: 28px;
	text-align: center !important;
}
.erpg-fin-print__table tbody td, .erpg-inv-print__table tbody td {
	padding: 5px 8px;
	border: 1px solid #E2E8F0;
}
.erpg-fin-print__table tbody tr:nth-child(even) td {
	background: #F8FAFC;
}
.erpg-fin-print__row-bold td, .erpg-fin-print__row-total td {
	font-weight: 700 !important;
	background: #EFF6FF !important;
}
.erpg-fin-print__row-year td {
	font-weight: 700 !important;
	background: #DBEAFE !important;
	color: #0F3D75;
	font-size: 10px;
}
.erpg-fin-print__notes {
	margin-top: 16px;
	page-break-inside: avoid;
}
.erpg-fin-print__notes-title {
	font-size: 11px;
	font-weight: 700;
	color: #0F3D75;
	margin-bottom: 8px;
	border-bottom: 2px solid #0F3D75;
	padding-bottom: 4px;
}
.erpg-fin-print__notes-grid {
	display: grid;
	grid-template-columns: repeat(4, 1fr);
	gap: 6px;
}
.erpg-fin-print__note-card {
	border: 1px solid #D9E1EC;
	border-radius: 4px;
	padding: 6px 8px;
	font-size: 8px;
	background: #fff;
	text-align: center;
}
.erpg-fin-print__footer, .erpg-inv-print__footer {
	margin-top: 14px;
	padding-top: 10px;
	border-top: 2px solid #0F3D75;
	font-size: 8px;
	color: #5A6B85;
}
.erpg-fin-print__footer-meta {
	margin-top: 6px;
	text-align: center;
}
@media print {
	.erpg-fin-print__banner, .erpg-inv-print__banner {
		-webkit-print-color-adjust: exact;
		print-color-adjust: exact;
	}
	.erpg-fin-print__row-year {
		page-break-before: always;
	}
}
"""

GLOBAL_LETTER_HEAD_HEADER_HTML = """
<div style="width:100%; border-bottom:1px solid #D9E1EC; padding-bottom:8px; margin-bottom:10px;">
  <table style="width:100%; border-collapse:collapse;">
    <tr>
      <td style="width:60%; vertical-align:top;">
        <div style="font-size:17px; font-weight:700; color:#0F3D75;">ERPGENEX</div>
        <div style="font-size:10px; color:#5A6B85;">Unified Enterprise Platform</div>
      </td>
      <td style="width:40%; text-align:right; vertical-align:top;">
        <div style="font-size:10px; color:#5A6B85;">{{ _("Printed on") }}: {{ frappe.utils.now_datetime().strftime("%Y-%m-%d %H:%M") }}</div>
      </td>
    </tr>
  </table>
</div>
"""

GLOBAL_LETTER_HEAD_FOOTER_HTML = """
<div style="width:100%; border-top:1px solid #D9E1EC; padding-top:6px; font-size:9px; color:#5A6B85;">
  <table style="width:100%; border-collapse:collapse;">
    <tr>
      <td style="width:65%;">ERPGENEX — Audit-ready enterprise print system</td>
      <td style="width:35%; text-align:right;">{{ _("Page") }} {{ (page|default(0, true)|int) + 1 }} {{ _("of") }} {{ topage|default(1, true)|int }}</td>
    </tr>
  </table>
</div>
"""


DEFAULT_PRINT_DOCTYPES = (
	# Sales
	"Sales Quotation",
	"Sales Order",
	"Delivery Note",
	"Sales Invoice",
	"Payment Entry",
	# Purchase
	"Purchase Request",
	"Purchase Order",
	"Purchase Receipt",
	"Purchase Invoice",
	# Inventory
	"Item",
	"Warehouse",
	"Stock Entry",
	"Stock Reconciliation",
	# Accounting
	"Journal Entry",
	"Bank Transaction",
	"Fiscal Year",
	# HR / Payroll
	"Employee",
	"HR Attendance",
	"HR Salary Slip",
	"HR Payroll Entry",
	"HR Payroll Run",
)


def _ensure_default_print_format_for_doctype(doctype: str) -> None:
	if not frappe.db.exists("DocType", doctype):
		return
	meta = frappe.get_meta(doctype)
	if meta.istable or meta.issingle:
		return

	format_name = f"{DEFAULT_PRINT_FORMAT_PREFIX}{doctype}"
	existing = frappe.db.get_value("Print Format", {"name": format_name
	}, "name")
	if not existing:
		doc = frappe.get_doc(
			{
				"doctype": "Print Format",
				"name": format_name,
				"doc_type": doctype,
				"custom_format": 0,
				"standard": "No",
				"disabled": 0,
				"print_format_type": "Jinja",
				"margin_top": 20,
				"margin_bottom": 18,
				"margin_left": 12,
				"margin_right": 12,
				"font": "Inter",
				"font_size": 11
	}
		)
		doc.insert(ignore_permissions=True)

	# Force default print format to the global one for unified rollout.
	frappe.db.set_value("DocType", doctype, "default_print_format", format_name, update_modified=False)


def ensure_default_print_formats() -> None:
	"""Create and assign ERPGENEX default print formats across core business doctypes."""
	if not frappe.db.exists("DocType", "Print Format"):
		return
	for dt in DEFAULT_PRINT_DOCTYPES:
		try:
			_ensure_default_print_format_for_doctype(dt)
		except Exception:
			frappe.log_error(frappe.get_traceback(), f"Omnexa: ensure default print format for {dt}")


def ensure_default_letter_head() -> str | None:
	"""Ensure a default global letter head with header + footer exists and is enabled."""
	if not frappe.db.exists("DocType", "Letter Head"):
		return None

	name = frappe.db.get_value("Letter Head", {"letter_head_name": GLOBAL_LETTER_HEAD_NAME
	}, "name")
	if name:
		frappe.db.set_value("Letter Head", name, "disabled", 0, update_modified=False)
		frappe.db.set_value("Letter Head", name, "is_default", 1, update_modified=False)
		frappe.db.set_value("Letter Head", name, "source", "HTML", update_modified=False)
		frappe.db.set_value("Letter Head", name, "footer_source", "HTML", update_modified=False)
		frappe.db.set_value("Letter Head", name, "content", GLOBAL_LETTER_HEAD_HEADER_HTML, update_modified=False)
		frappe.db.set_value("Letter Head", name, "footer", GLOBAL_LETTER_HEAD_FOOTER_HTML, update_modified=False)
		return name

	doc = frappe.get_doc(
		{
			"doctype": "Letter Head",
			"letter_head_name": GLOBAL_LETTER_HEAD_NAME,
			"is_default": 1,
			"disabled": 0,
			"source": "HTML",
			"footer_source": "HTML",
			"content": GLOBAL_LETTER_HEAD_HEADER_HTML,
			"footer": GLOBAL_LETTER_HEAD_FOOTER_HTML
	}
	)
	doc.insert(ignore_permissions=True)
	return doc.name


def ensure_global_print_design_system() -> None:
	"""Create/update a global print style and set it as site default."""
	if not frappe.db.exists("DocType", "Print Style") or not frappe.db.exists("DocType", "Print Settings"):
		return

	style_name = frappe.db.get_value("Print Style", {"print_style_name": GLOBAL_PRINT_STYLE_NAME
	}, "name")
	if style_name:
		frappe.db.set_value("Print Style", style_name, "css", GLOBAL_PRINT_CSS, update_modified=False)
		frappe.db.set_value("Print Style", style_name, "disabled", 0, update_modified=False)
	else:
		style_doc = frappe.get_doc(
			{
				"doctype": "Print Style",
				"print_style_name": GLOBAL_PRINT_STYLE_NAME,
				"css": GLOBAL_PRINT_CSS,
				"disabled": 0
	}
		)
		style_doc.insert(ignore_permissions=True)
		style_name = style_doc.name

	settings = frappe.get_single("Print Settings")
	settings.print_style = style_name
	settings.pdf_page_size = "A4"
	settings.repeat_header_footer = 1
	settings.send_print_as_pdf = 1
	settings.with_letterhead = 1
	settings.allow_page_break_inside_tables = 0
	settings.font = "Inter"
	settings.font_size = 9
	# Enforce global letter head/footer visibility on all prints.
	ensure_default_letter_head()
	# Corporate identity engine: point the letter head at per-company
	# identity (logo/brand/tax) — idempotent, safe on every migrate.
	try:
		from omnexa_core.omnexa_core.corporate_identity import ensure_corporate_letter_head

		ensure_corporate_letter_head()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: corporate letter head")
	settings.save(ignore_permissions=True)
	ensure_default_print_formats()
