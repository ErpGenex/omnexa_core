# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Universal Jinja Print Format for every printable DocType.

Creates one "Omnexa Universal - <DocType>" Print Format per non-child,
non-single DocType. The template is fully generic: it renders the document
header (company + doc identity + status), every data field, every child
table, currency totals, and signature/footer blocks — bilingual (ar/en RTL)
and portable across servers because it only relies on standard Frappe
print-context globals (``doc``, ``frappe.db.get_value``, ``frappe.get_meta``,
``_``, ``frappe.lang``).
"""

from __future__ import annotations

import hashlib

import frappe

PRINT_FORMAT_PREFIX = "Omnexa Universal - "

# Field types that carry layout/UI only — never printed as data.
_SKIP_FIELD_TYPES = (
	"Section Break",
	"Column Break",
	"Tab Break",
	"Table",
	"Table MultiSelect",
	"HTML",
	"Button",
	"Fold",
	"Heading",
	"Image",
	"Attach Image",
	"Signature",
	"Geolocation",
	"JSON",
	"Code",
	"Password",
	"Barcode",
)

_UNIVERSAL_HTML = r"""{% set _lang = frappe.lang or 'en' %}
{% set _id = corporate_identity(doc) %}
{% set _rtl = _lang in ['ar', 'he', 'fa', 'ur'] %}
{% set _co = frappe.db.get_value('Company', doc.company, ['company_name', 'abbr', 'default_currency'], as_dict=True) if doc.company else none %}
{% set _bn = _id.branch_display or (frappe.db.get_value('Branch', doc.branch, 'branch_name') if doc.branch and frappe.db.exists('DocType', 'Branch') and frappe.db.exists('Branch', doc.branch) else (doc.branch or '')) %}
{% set _has_act = doc.activity and frappe.db.exists('DocType', 'Activity') and frappe.db.exists('Activity', doc.activity) %}
{% set _act = frappe.db.get_value('Activity', doc.activity, ['activity_name_ar', 'activity_name_en'], as_dict=True) if _has_act else none %}
{% set _an = (_act.activity_name_ar if _lang == 'ar' and _act.activity_name_ar else _act.activity_name_en) or (doc.activity or '') %}
{% set _ds = doc.docstatus if doc.docstatus is not none else 0 %}
{% set _brand = _id.brand_primary or '#1e5aa8' %}
{% set _brand2 = _id.brand_secondary or '#1a5a9e' %}
<style>
.upf-head { border-bottom-color: {{ _brand }} !important; }
.upf-co-name, .upf-dn, .upf-table-title { color: {{ _brand }} !important; }
.upf-table th { background: {{ _brand }} !important; }
.upf-money { background: #F0F6FC !important; border-color: #D7E3F4 !important; }
.upf-money .upf-value { color: {{ _brand }} !important; }
.upf-status.st1 { background: #E8F0FB !important; color: {{ _brand }} !important; }
</style>
{% macro link_value(df, source) -%}
{%- set _v = source.get(df.fieldname) -%}
{%- if df.fieldtype == 'Link' and df.options and _v -%}
{%- set _lm = frappe.get_meta(df.options) -%}
{%- set _cands = [] -%}
{%- if _lm and _lm.title_field -%}{% set _cands = [_lm.title_field] -%}
{%- elif df.options == 'Activity' -%}{% set _cands = ['activity_name_ar', 'activity_name_en'] if frappe.lang == 'ar' else ['activity_name_en', 'activity_name_ar'] -%}
{%- elif df.options == 'Branch' -%}{% set _cands = ['branch_name'] -%}
{%- elif df.options == 'Company' -%}{% set _cands = ['company_name'] -%}
{%- endif -%}
{%- set _ns = namespace(lt='') -%}
{%- for cand in _cands -%}
{%- if not _ns.lt and _lm and (_lm.fields | selectattr('fieldname', 'equalto', cand) | list | length) -%}
{%- set _ns.lt = frappe.db.get_value(df.options, _v, cand) or '' -%}
{%- endif -%}
{%- endfor -%}
{{- _ns.lt or _v -}}
{%- elif df.fieldtype == 'Dynamic Link' and _v -%}
{%- set _dt = source.get(df.options) -%}
{%- if _dt and frappe.db.exists('DocType', _dt) -%}
{%- set _lm2 = frappe.get_meta(_dt) -%}
{%- set _lt2 = frappe.db.get_value(_dt, _v, _lm2.title_field) if _lm2 and _lm2.title_field else '' -%}
{{- _lt2 or _v -}}
{%- else -%}{{- _v -}}{%- endif -%}
{%- elif df.fieldtype == 'Password' -%}
••••••
{%- elif df.fieldtype == 'Check' -%}
{%- if _v %}{{ _('Yes') }}{% else %}{{ _('No') }}{% endif -%}
{%- else -%}
{{- source.get_formatted(df.fieldname) -}}
{%- endif -%}
{%- endmacro %}
<div class="upf" dir="{{ 'rtl' if _rtl else 'ltr' }}" lang="{{ _lang }}">
	<div class="upf-head">
		<div class="upf-co">
			{%- if _id.logo_url %}<img class="upf-logo" src="{{ _id.logo_url }}" alt="" />{% endif -%}
			<div class="upf-co-name">{{ _id.display_name or _co.company_name or doc.company or '' }}</div>
			<div class="upf-co-sub">
				{%- if _co.abbr %}{{ _co.abbr }}{% endif -%}
				{%- if _bn %} · {{ _bn }}{% endif -%}
				{%- if _an %} · {{ _an }}{% endif -%}
			</div>
			{%- if _id.tax_id or _id.cr_number %}
			<div class="upf-co-sub upf-co-tax">
				{%- if _id.tax_id %}{{ _('Tax ID') }}: {{ _id.tax_id }}{% endif -%}
				{%- if _id.tax_id and _id.cr_number %} · {% endif -%}
				{%- if _id.cr_number %}{{ _('CR') }}: {{ _id.cr_number }}{% endif -%}
			</div>
			{%- endif -%}
		</div>
		<div class="upf-doc">
			<div class="upf-dt">{{ _(doc.doctype) }}</div>
			<div class="upf-dn">{{ doc.name }}</div>
			<div class="upf-dmeta">
				{%- if doc.get('amended_from') %}<span>{{ _('Amends') }}: {{ doc.amended_from }}</span>{% endif -%}
				<span class="upf-status st{{ _ds }}">
					{{- [_('Draft'), _('Submitted'), _('Cancelled')][_ds] -}}
				</span>
			</div>
		</div>
	</div>

	<div class="upf-grid">
		{%- for df in doc.meta.fields -%}
			{%- if df.fieldtype not in _SKIP_FIELD_TYPES and df.fieldtype != 'Currency' and df.label -%}
				{%- set _v = link_value(df, doc) -%}
				{%- if df.fieldname in ['workflow_state', 'status', 'workflow_action', 'state'] -%}
				{%- set _v = _v | replace('Omnexa ', '') | replace('ErpGenEx ', '') | replace('ERPGenEX ', '') -%}
				{%- endif -%}
				{%- if _v not in [none, '', 'None'] -%}
				<div class="upf-cell">
					<div class="upf-label">{{ _(df.label) }}</div>
					<div class="upf-value">{{ _v }}</div>
				</div>
				{%- endif -%}
			{%- endif -%}
		{%- endfor -%}
	</div>

	{%- set _money = [] -%}
	{%- for df in doc.meta.fields -%}
		{%- if df.fieldtype == 'Currency' and df.label -%}
			{%- set _mv = doc.get_formatted(df.fieldname) -%}
			{%- if _mv not in [none, '', 'None'] -%}
				{%- set _dummy = _money.append((df, _mv)) -%}
			{%- endif -%}
		{%- endif -%}
	{%- endfor -%}
	{%- if _money %}
	<div class="upf-totals">
		{%- for df, mv in _money %}
		<div class="upf-cell upf-money">
			<div class="upf-label">{{ _(df.label) }}</div>
			<div class="upf-value">{{ mv }}</div>
		</div>
		{%- endfor %}
	</div>
	{%- endif %}

	{%- for df in doc.meta.fields if df.fieldtype == 'Table' -%}
		{%- set _rows = doc.get(df.fieldname) or [] -%}
		{%- if _rows %}
			{%- set _cmeta = frappe.get_meta(df.options) -%}
			{%- set _cols = [] -%}
			{%- for cf in _cmeta.fields if cf.fieldtype not in _SKIP_FIELD_TYPES and cf.fieldtype != 'Table' and not cf.hidden and cf.label -%}
				{%- set _dummy = _cols.append(cf) -%}
			{%- endfor -%}
			<div class="upf-table-block">
				<div class="upf-table-title">{{ _(df.label) or df.label or df.fieldname }}</div>
				<table class="upf-table">
					<thead>
						<tr>
							{%- for cf in _cols %}<th>{{ _(cf.label) }}</th>{% endfor -%}
						</tr>
					</thead>
					<tbody>
						{%- for row in _rows %}
						<tr>
							{%- for cf in _cols %}<td>{{ link_value(cf, row) }}</td>{% endfor -%}
						</tr>
						{%- endfor -%}
					</tbody>
				</table>
			</div>
		{%- endif -%}
	{%- endfor -%}

	<div class="upf-sign">
		<div class="upf-sign-cell"><div class="upf-sign-line"></div><div>{{ _('Prepared by') }}</div></div>
		<div class="upf-sign-cell"><div class="upf-sign-line"></div><div>{{ _('Approved by') }}</div></div>
		<div class="upf-sign-cell"><div class="upf-sign-line"></div><div>{{ _('Date') }}</div></div>
	</div>

	<div class="upf-foot">
		<span>
			{%- if _id.name %}{{ _id.name }}{% endif -%}
			{%- if _id.address %} · {{ _id.address }}{% endif -%}
			{%- if _id.currency %} · {{ _id.currency }}{% endif -%}
		</span>
		<span>{{ _('Printed on') }} {{ frappe.utils.nowdate() }} · {{ doc.doctype }} · {{ doc.name }}</span>
	</div>
</div>
{% if print_settings is defined and print_settings.repeat_header_footer %}
<div id="footer-html" class="visible-pdf">
	<div style="width:100%; border-top:1px solid #e5e7eb; padding-top:6px; font-size:8px; color:#9ca3af; display:flex; justify-content:space-between;">
		<span>{{ _id.name or '' }}{% if _id.tax_id %} · {{ _('Tax ID') }}: {{ _id.tax_id }}{% endif %}</span>
		<span>{{ _('Page') }} <span class="page"></span> {{ _('of') }} <span class="topage"></span></span>
	</div>
</div>
{% endif %}
"""

_UNIVERSAL_CSS = r"""
.upf-logo { max-height: 48px; max-width: 140px; object-fit: contain; margin-bottom: 4px; display: block; }
.upf-co-tax { font-size: 8px; color: #9ca3af; }
.upf { font-family: 'Segoe UI', Tahoma, Arial, sans-serif; color: #1f2937; font-size: 12px; direction: inherit; }
/* wkhtmltopdf picks the first installed family per text run — Arabic docs
   need an Arabic face first or glyphs render as tofu. Cairo/Amiri are
   installed server-side by ensure_pdf_arabic_fonts() (omnexa_core install). */
.upf[dir="rtl"] { font-family: 'Cairo', 'Amiri', 'Segoe UI', Tahoma, Arial, sans-serif; }
.upf-head { display: flex; justify-content: space-between; align-items: flex-start; border-bottom: 3px solid #1e5aa8; padding-bottom: 10px; margin-bottom: 14px; }
.upf-co-name { font-size: 20px; font-weight: 700; color: #1e5aa8; }
.upf-co-sub { font-size: 11px; color: #6b7280; margin-top: 2px; }
.upf-doc { text-align: right; }
[dir="rtl"] .upf-doc { text-align: left; }
.upf-dt { font-size: 15px; font-weight: 600; color: #111827; }
.upf-dn { font-size: 14px; font-weight: 700; color: #1e5aa8; margin-top: 2px; }
.upf-dmeta { margin-top: 6px; font-size: 10px; color: #6b7280; display: flex; gap: 8px; justify-content: flex-end; align-items: center; }
[dir="rtl"] .upf-dmeta { justify-content: flex-start; }
.upf-status { padding: 2px 10px; border-radius: 10px; font-weight: 600; font-size: 10px; }
.upf-status.st0 { background: #fef3c7; color: #92400e; }
.upf-status.st1 { background: #dcfce7; color: #166534; }
.upf-status.st2 { background: #fee2e2; color: #991b1b; }
.upf-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(210px, 1fr)); gap: 8px 18px; margin-bottom: 14px; }
.upf-cell { border: 1px solid #e5e7eb; border-radius: 6px; padding: 6px 10px; background: #f9fafb; break-inside: avoid; }
.upf-label { font-size: 10px; color: #6b7280; text-transform: uppercase; letter-spacing: .03em; }
.upf-value { font-size: 12px; font-weight: 600; color: #111827; margin-top: 2px; word-break: break-word; }
.upf-totals { display: grid; grid-template-columns: repeat(auto-fill, minmax(210px, 1fr)); gap: 8px 18px; margin-bottom: 14px; }
.upf-money { background: #eff6ff; border-color: #bfdbfe; }
.upf-money .upf-value { color: #1e5aa8; font-size: 14px; }
.upf-table-block { margin-bottom: 16px; break-inside: auto; }
.upf-table-title { font-size: 13px; font-weight: 700; color: #1e5aa8; margin-bottom: 6px; }
.upf-table { width: 100%; border-collapse: collapse; font-size: 11px; }
.upf-table th { background: #1e5aa8; color: #fff; padding: 6px 8px; text-align: left; font-weight: 600; }
[dir="rtl"] .upf-table th, [dir="rtl"] .upf-table td { text-align: right; }
.upf-table td { border: 1px solid #e5e7eb; padding: 5px 8px; }
.upf-table tbody tr:nth-child(even) td { background: #f9fafb; }
.upf-sign { display: flex; justify-content: space-between; margin-top: 48px; gap: 30px; }
.upf-sign-cell { flex: 1; text-align: center; font-size: 11px; color: #374151; }
.upf-sign-line { border-top: 1px solid #9ca3af; margin-bottom: 6px; height: 34px; }
.upf-foot { margin-top: 20px; padding-top: 8px; border-top: 1px solid #e5e7eb; font-size: 9px; color: #9ca3af; display: flex; justify-content: space-between; }
@media print {
	.upf-cell, .upf-money, .upf-table-block { break-inside: avoid; }
}
"""


def _candidate_doctypes() -> list[str]:
	return frappe.get_all(
		"DocType",
		filters={"istable": 0, "issingle": 0, "is_virtual": 0},
		pluck="name",
	)


def _existing_formats() -> dict[str, tuple[str, str]]:
	"""name -> (md5(html), md5(css)) for formats we manage."""
	rows = frappe.db.sql(
		"SELECT name, MD5(IFNULL(html,'')) h, MD5(IFNULL(css,'')) c "
		"FROM `tabPrint Format` WHERE name LIKE %s",
		(f"{PRINT_FORMAT_PREFIX}%",),
		as_dict=True,
	)
	return {r.name: (r.h, r.c) for r in rows}


def ensure_universal_print_formats() -> dict:
	"""Create/update the universal print format for every printable DocType.

	Idempotent and cheap on repeat runs: existing formats are compared by
	content hash and only rewritten when the template changes.
	"""
	created = updated = skipped = 0
	html_hash = hashlib.md5(_UNIVERSAL_HTML.encode()).hexdigest()
	css_hash = hashlib.md5(_UNIVERSAL_CSS.encode()).hexdigest()
	existing = _existing_formats()

	for doctype in _candidate_doctypes():
		meta = frappe.get_meta(doctype)
		name = f"{PRINT_FORMAT_PREFIX}{doctype}"
		module = meta.module or "Core"

		if name in existing:
			if existing[name] == (html_hash, css_hash):
				skipped += 1
				continue
			frappe.db.set_value(
				"Print Format",
				name,
				{"html": _UNIVERSAL_HTML, "css": _UNIVERSAL_CSS},
				update_modified=False,
			)
			updated += 1
			continue

		pf = frappe.get_doc(
			{
				"doctype": "Print Format",
				"name": name,
				"print_format_for": "DocType",
				"doc_type": doctype,
				"module": module,
				"print_format_type": "Jinja",
				"custom_format": 1,
				"standard": "No",
				"disabled": 0,
				"html": _UNIVERSAL_HTML,
				"css": _UNIVERSAL_CSS,
			}
		)
		pf.insert(ignore_permissions=True)
		created += 1

	frappe.db.commit()
	return {"created": created, "updated": updated, "unchanged": skipped}
