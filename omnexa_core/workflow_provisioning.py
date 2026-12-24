# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Generic idempotent Frappe Workflow provisioning.

Shared by ERPGenex apps so every site gets identical approval/lifecycle
workflows. ``Workflow State`` and ``Workflow Action Master`` records are
created on demand; existing records are never overwritten.

Usage::

    from omnexa_core.workflow_provisioning import ensure_workflow

    ensure_workflow(
        "My Doc Approval", "My Doc", "status",
        ["Draft", "Pending", "Approved"],
        [
            ("Draft", "Submit", "Pending", ["Projects User"], ""),
            ("Pending", "Approve", "Approved", ["Projects Manager"], ""),
        ],
    )
"""

from __future__ import annotations

import frappe


def ensure_state(name: str, style: str = "Warning") -> str:
	if frappe.db.exists("Workflow State", name):
		return name
	doc = frappe.new_doc("Workflow State")
	doc.workflow_state_name = name
	doc.style = style
	doc.insert(ignore_permissions=True)
	return doc.name


def ensure_action(name: str) -> str:
	if frappe.db.exists("Workflow Action Master", name):
		return name
	doc = frappe.new_doc("Workflow Action Master")
	doc.workflow_action_name = name
	doc.insert(ignore_permissions=True)
	return doc.name


def _existing_roles() -> set[str]:
	return set(frappe.get_all("Role", pluck="name"))


def ensure_workflow(
	name: str,
	doc_type: str,
	state_field: str,
	states: list[str],
	transitions: list[tuple],
	*,
	send_email_alert: bool = False,
	editable_states: tuple = ("Draft", "Open", "Planned", "Received"),
	system_manager: str = "System Manager",
) -> None:
	"""Create or rebuild a Workflow document.

	``transitions`` rows are ``(state, action, next_state, [roles], condition)``.
	Roles that do not exist on the site are skipped so provisioning never
	fails on apps installed without a module's roles.
	"""
	if not frappe.db.exists("DocType", doc_type):
		return
	valid_roles = _existing_roles()
	if frappe.db.exists("Workflow", name):
		wf = frappe.get_doc("Workflow", name)
	else:
		wf = frappe.new_doc("Workflow")
		wf.name = name
		wf.workflow_name = name
		wf.document_type = doc_type
		wf.workflow_state_field = state_field
	wf.is_active = 1
	wf.send_email_alert = 1 if send_email_alert else 0

	wf.states = []
	for state in states:
		wf.append("states", {
			"state": ensure_state(state),
			"doc_status": "0",
			"allow_edit": "All" if state in editable_states else system_manager,
		})
	wf.transitions = []
	for state, action, next_state, roles, condition in transitions:
		ensure_action(action)
		for role in roles:
			if role not in valid_roles:
				continue
			wf.append("transitions", {
				"state": ensure_state(state),
				"action": ensure_action(action),
				"next_state": ensure_state(next_state),
				"allowed": role,
				"condition": condition or "",
			})
	wf.save(ignore_permissions=True)
