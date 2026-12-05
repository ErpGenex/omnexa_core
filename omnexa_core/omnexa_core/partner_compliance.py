# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Partner legal-document compliance (T2.8).

Daily job recomputes ``Company Partner.legal_doc_alert`` for every partner
that has linked legal documents. Per Q11 the default posture is
**warning-only**; activities may later opt into hard blocks via settings.
"""

from __future__ import annotations

import frappe


def refresh_partner_legal_doc_flags() -> dict:
	"""Recompute legal_doc_alert for all Company Partner records."""
	updated = 0
	for name in frappe.get_all("Company Partner", pluck="name"):
		try:
			doc = frappe.get_doc("Company Partner", name)
			old = doc.legal_doc_alert
			doc.refresh_legal_doc_alert()
			if doc.legal_doc_alert != old:
				doc.db_set("legal_doc_alert", doc.legal_doc_alert, update_modified=False)
				updated += 1
		except Exception:
			frappe.log_error(frappe.get_traceback(), f"partner compliance: {name}")
	return {"partners_checked": frappe.db.count("Company Partner"), "flags_updated": updated}


def check_partner_legal_doc_expiry() -> None:
	"""Scheduler entry (daily)."""
	refresh_partner_legal_doc_flags()
