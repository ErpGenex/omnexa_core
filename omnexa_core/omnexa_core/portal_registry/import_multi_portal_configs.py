# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Import legacy multi_portal role JSON configs into the Portal registry.

Each ``config/multi_portal/roles/<domain>_<role>_role_config.json`` becomes:

* one ``Portal`` DocType per unique ``(application, portal)`` pair, with the
  merged role configs stored under ``config.role_configs`` (the existing
  multi_portal engine keeps rendering from these — nothing is removed), and
* one ``Portal Access`` row binding the Frappe ``Role`` to that portal.

Idempotent: re-running updates config and skips duplicate bindings.
Roles that do not exist as Frappe Roles are reported, not created.
"""

from __future__ import annotations

import json
import os
from collections import defaultdict

import frappe
from frappe import _

CONFIG_DIR = os.path.join(
	os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
	"config",
	"multi_portal",
	"roles",
)

_APP_TO_PORTAL_TYPE = {
	"healthcare": "Patient",
	"education": "Student",
	"commerce": "Customer",
}


def _norm_role(name: str) -> str:
	return (name or "").lower().replace(" ", "_").replace("-", "_")


def _frappe_roles_for_portal_role(app: str, portal_role_id: str) -> list[str]:
	"""Actual Frappe Role names mapped to ``portal_role_id`` via
	``FRAPPE_ROLE_PORTAL_MAP``. Role DocType names are matched by their
	normalized form so 'Sales User' satisfies key 'sales_user'."""
	try:
		from omnexa_core.multi_portal.user_resolver import FRAPPE_ROLE_PORTAL_MAP
	except Exception:
		return []
	keys = {
		key
		for key, portal_role in FRAPPE_ROLE_PORTAL_MAP.get(app, {}).items()
		if portal_role == portal_role_id
	}
	if not keys:
		return []
	out = []
	for role_name in frappe.get_all("Role", pluck="name"):
		if _norm_role(role_name) in keys:
			out.append(role_name)
	return out


def _ensure_binding(portal: str, role: str) -> bool:
	if frappe.db.exists(
		"Portal Access",
		{"portal": portal, "role": role, "user": ["is", "not set"]},
	):
		return False
	frappe.get_doc(
		{"doctype": "Portal Access", "portal": portal, "role": role}
	).insert(ignore_permissions=True)
	return True


def _iter_configs():
	for fname in sorted(os.listdir(CONFIG_DIR)):
		if not fname.endswith(".json") or fname.endswith(".json.json"):
			continue
		path = os.path.join(CONFIG_DIR, fname)
		try:
			with open(path, encoding="utf-8") as fh:
				yield json.load(fh)
		except Exception:
			frappe.log_error(title=f"portal import: bad config {fname}", message=frappe.get_traceback())


def import_multi_portal_configs(publish: bool = False) -> dict:
	"""Create/update Portal + Portal Access records from role JSON configs."""
	groups = defaultdict(dict)  # (application, portal) -> {role_id: config}
	for cfg in _iter_configs():
		app = cfg.get("application")
		portal = cfg.get("portal") or cfg.get("role_id")
		role_id = cfg.get("role_id")
		if not app or not portal or not role_id:
			continue
		groups[(app, portal)][role_id] = cfg

	created_portals, updated_portals, created_bindings, skipped_roles = [], [], [], []

	for (app, portal_slug), role_configs in sorted(groups.items()):
		portal_id = f"{app}-{portal_slug}"
		role_name = next(iter(role_configs.values())).get("role_name") or portal_slug

		config_payload = {"role_configs": role_configs, "source": "multi_portal_json"}

		if frappe.db.exists("Portal", {"portal_id": portal_id}):
			doc = frappe.get_doc("Portal", {"portal_id": portal_id})
			doc.config = frappe.as_json(config_payload)
			doc.title = role_name
			doc.app = f"omnexa_{app}"
			doc.portal_type = _APP_TO_PORTAL_TYPE.get(app, "Custom")
			doc.route = portal_slug
			doc.engine = "Multi-Portal"
			if publish and doc.status == "Draft":
				doc.status = "Published"
				doc.version = (doc.version or 0) + 1
				doc.published_at = frappe.utils.now()
			doc.save(ignore_permissions=True)
			updated_portals.append(portal_id)
		else:
			doc = frappe.get_doc(
				{
					"doctype": "Portal",
					"portal_id": portal_id,
					"title": role_name,
					"app": f"omnexa_{app}",
					"portal_type": _APP_TO_PORTAL_TYPE.get(app, "Custom"),
					"status": "Published" if publish else "Draft",
					"route": portal_slug,
					"engine": "Multi-Portal",
					"version": 1,
					"published_at": frappe.utils.now() if publish else None,
					"config": frappe.as_json(config_payload),
					"description": _("Imported from multi_portal role config.")
				}
			)
			doc.insert(ignore_permissions=True)
			created_portals.append(portal_id)

		# Bind Frappe Roles to this portal. Sources, in order:
		#  1. FRAPPE_ROLE_PORTAL_MAP (authoritative role→portal-role mapping)
		#  2. role_name when it happens to be a real Frappe Role
		bound_roles = set()
		for role_id_inner, cfg in role_configs.items():
			for frappe_role in _frappe_roles_for_portal_role(app, role_id_inner):
				if _ensure_binding(doc.name, frappe_role):
					created_bindings.append({"portal": portal_id, "role": frappe_role})
				bound_roles.add(frappe_role)
			frappe_role = cfg.get("role_name")
			if not frappe_role or frappe_role in bound_roles:
				continue
			if not frappe.db.exists("Role", frappe_role):
				skipped_roles.append({"portal": portal_id, "role": frappe_role, "role_id": role_id_inner})
				continue
			if _ensure_binding(doc.name, frappe_role):
				created_bindings.append({"portal": portal_id, "role": frappe_role})

	frappe.db.commit()
	return {
		"portals_created": created_portals,
		"portals_updated": updated_portals,
		"bindings_created": created_bindings,
		"skipped_roles": skipped_roles,
	}
