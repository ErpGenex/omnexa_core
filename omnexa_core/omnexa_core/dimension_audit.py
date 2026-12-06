# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""L7 — audit trail for org-dimension and account-field changes.

``on_update`` doc-event handler: diffs watched dimension/account fields
against the pre-save document and appends an ``Event Audit Log`` row
(payload = JSON field diff). Sidecar-only; never mutates the document.
"""

from __future__ import annotations

import hashlib
import json

import frappe

# Header-level fields whose changes are audit-relevant.
WATCHED_FIELDS = (
	"company",
	"branch",
	"activity",
	"project",
	"warehouse",
	"cost_center",
	"account",
	"wip_account",
	"finished_goods_account",
	"variance_account",
	"inventory_account",
	"expense_account",
	"payable_account",
	"receivable_account",
	"settlement_account",
	"retention_account",
)


def audit_dimension_changes(doc, method=None) -> None:
	doctype = getattr(doc, "doctype", None)
	if not doctype or doc.is_new():
		return
	before = doc.get_doc_before_save()
	if not before:
		return

	changes = {}
	for field in WATCHED_FIELDS:
		old = before.get(field)
		new = doc.get(field)
		if (old or None) != (new or None):
			changes[field] = {"from": old, "to": new}
	if not changes:
		return

	payload = {
		"action": "dimension_change",
		"doctype": doctype,
		"docname": doc.name,
		"changes": changes,
		"user": frappe.session.user,
	}
	serialized = json.dumps(payload, sort_keys=True, default=str)
	event_hash = hashlib.sha256(
		f"dimension_change|{doctype}|{doc.name}|{serialized}".encode()
	).hexdigest()
	if frappe.db.get_value("Event Audit Log", {"event_hash": event_hash}, "name"):
		return

	log = frappe.new_doc("Event Audit Log")
	log.event_name = "dimension_change"
	log.source_doctype = doctype
	log.source_docname = doc.name
	log.action = "update"
	log.ledger_domain = "OrgDimensions"
	log.company = getattr(doc, "company", None) or ""
	log.branch = getattr(doc, "branch", None) or ""
	log.event_payload = serialized
	log.event_hash = event_hash
	log.processing_status = "Projected"
	log.insert(ignore_permissions=True)
