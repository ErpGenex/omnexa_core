# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Print Format identity audit.

Classifies every custom Print Format by whether it uses the central
Corporate Document Identity Engine (``corporate_header`` /
``corporate_identity``), carries hardcoded branding, or is plain.

Run on any site::

    bench --site SITE execute \\
        omnexa_core.omnexa_core.print_format_audit.audit_print_formats

Returns a summary dict; pass ``detail=True`` for per-template rows.
"""

from __future__ import annotations

import re

import frappe

_BRAND_RE = re.compile(r"ERPGENEX|Omnexa|#[0-9a-fA-F]{6}", re.I)


def _classify(html: str, css: str) -> str:
	body = f"{html or ''}\n{css or ''}"
	if "corporate_header" in body or "corporate_identity" in body or "corporate_footer" in body:
		return "corporate_engine"
	if _BRAND_RE.search(body):
		return "hardcoded_branding"
	if not (html or "").strip():
		return "no_html"
	return "plain"


def audit_print_formats(detail: bool = False) -> dict:
	rows = frappe.get_all(
		"Print Format",
		filters={"custom_format": 1},
		fields=["name", "doc_type", "standard"],
		limit_page_length=0,
	)
	out = []
	counts = {"corporate_engine": 0, "hardcoded_branding": 0, "plain": 0, "no_html": 0}
	for r in rows:
		pf = frappe.db.get_value("Print Format", r.name, ["html", "css"], as_dict=True) or {}
		cat = _classify(pf.get("html"), pf.get("css"))
		counts[cat] += 1
		if detail:
			out.append(
				{
					"name": r.name,
					"doc_type": r.doc_type,
					"standard": r.standard,
					"classification": cat,
				}
			)
	result = {
		"total_custom": len(rows),
		"universal_engine": sum(
			1 for r in rows if (r.name or "").startswith("Omnexa Universal")
		),
		"counts": counts,
	}
	if detail:
		result["templates"] = out
	return result
