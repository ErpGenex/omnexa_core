# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""System-wide automatic document coding.

Every ``code`` field (``code`` or ``*_code``) on a saved document is
auto-filled when empty, using a per-DocType series so codes stay unique
and traceable to the document type:

    {DOCTYPE_PREFIX}-{YYYY}-{#####}

The prefix comes from the doctype's ``Document Naming Rule`` when one
exists (same series the document name uses), otherwise a deterministic
acronym derived from the DocType name. Only empty fields are filled —
user-entered and imported codes are never overwritten, and external /
regulatory code fields (HS, ATC, tax, country, PIN…) are excluded.
"""

from __future__ import annotations

import re

import frappe
from frappe.model.naming import make_autoname

# DocTypes that must never receive auto codes.
_SKIP_DOCTYPES = {
	"DocType", "Custom Field", "Property Setter", "Module Def", "Workspace",
	"Dashboard Chart", "Number Card", "Report", "Report Column", "Report Link",
	"Print Format", "Print Style", "Role", "User", "Series",
	"Document Naming Rule", "Document Naming Rule Condition",
	"Document Naming Settings", "Activity", "Branch", "Company",
	"Activity Template", "Activity Manifest", "Branch Activity",
	"Workflow", "Workflow State", "Workflow Action Master",
}

# Field names that hold *external* codes — they must stay manual/blank.
_SKIP_FIELDS = {
	"hs_code", "atc_code", "tax_code", "country_code", "pin_code",
	"zip_code", "postal_code", "area_code", "dial_code", "language_code",
	"currency_code", "sic_code", "naics_code", "isic_code", "unspsc_code",
}

# Label keywords that mark a field as an external standard code.
_SKIP_LABEL_RE = re.compile(
	r"(HS|ATC|SIC|NAICS|ISIC|UNSPSC|Tax|Country|PIN|ZIP|Postal|"
	r"Currency|Language|Dial|Area|IFSC|SWIFT|IBAN|Sort Code|Routing)",
	re.IGNORECASE,
)

_BREAKS = {"Section Break", "Column Break", "Tab Break", "HTML", "Button", "Table", "Table MultiSelect", "Fold"}

_PREFIX_CACHE: dict[str, str] = {}


def _is_code_field(df) -> bool:
	fn = df.fieldname or ""
	if not (fn == "code" or fn.endswith("_code")):
		return False
	if fn in _SKIP_FIELDS:
		return False
	if df.fieldtype in _BREAKS or df.fieldtype == "Link":
		return False
	label = df.label or ""
	if _SKIP_LABEL_RE.search(label):
		return False
	return True


def _acronym(doctype: str) -> str:
	"""Deterministic series prefix from the DocType name."""
	stop = {"the", "of", "and", "for", "in", "on", "a", "an", "to"}
	words = [w for w in re.split(r"[^A-Za-z0-9]+", doctype) if w and w.lower() not in stop]
	acronym = "".join(w[0] for w in words).upper()
	if len(acronym) < 2:
		acronym = (words[0] if words else doctype)[:4].upper()
	return re.sub(r"[^A-Z0-9]", "", acronym)[:6] or "DOC"


def _prefix_for(doctype: str) -> str:
	"""Series prefix: Document Naming Rule first, acronym fallback."""
	if doctype in _PREFIX_CACHE:
		return _PREFIX_CACHE[doctype]
	prefix = None
	try:
		rule = frappe.db.get_value(
			"Document Naming Rule",
			{"document_type": doctype, "disabled": 0},
			["prefix", "prefix_digits"],
			as_dict=True,
		)
		if rule and rule.prefix:
			prefix = rule.prefix.rstrip("-")
	except Exception:
		prefix = None
	if not prefix:
		prefix = _acronym(doctype)
	_PREFIX_CACHE[doctype] = prefix
	return prefix


def _next_code(doctype: str, df=None) -> str:
	"""Generate the next code in the doctype's series.

	Honours the field's ``length`` constraint by falling back to a more
	compact pattern when the full ``PREFIX-YYYY-#####`` form would not fit.
	"""
	prefix = _prefix_for(doctype)
	maxlen = int(getattr(df, "length", 0) or 0)
	if not maxlen:
		return make_autoname(f"{prefix}-.YYYY.-.#####")
	# Full form: PREFIX-YYYY-##### → len(prefix) + 11
	if maxlen >= len(prefix) + 11:
		return make_autoname(f"{prefix}-.YYYY.-.#####")
	# Compact form: PREFIX + as many digits as fit (min 1).
	if maxlen > len(prefix):
		return make_autoname(prefix + "." + "#" * (maxlen - len(prefix)))
	# Field shorter than the prefix: numeric-only series.
	return make_autoname("." + "#" * max(1, maxlen))


def assign_document_codes(doc, method=None) -> None:
	"""Fill empty code fields on new/saved documents (system-wide)."""
	if frappe.flags.in_install or frappe.flags.in_patch:
		return
	if frappe.session.user == "Guest":
		return
	doctype = getattr(doc, "doctype", None)
	if not doctype or doctype in _SKIP_DOCTYPES:
		return
	try:
		meta = doc.meta
	except Exception:
		return
	if meta.issingle or meta.istable:
		return
	if getattr(getattr(doc, "flags", None), "ignore_auto_code", False):
		return
	for df in meta.fields:
		if not _is_code_field(df):
			continue
		if doc.get(df.fieldname):
			continue
		code = _next_code(doctype, df)
		doc.set(df.fieldname, code)
