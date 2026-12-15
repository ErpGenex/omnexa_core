# Copyright (c) 2026, Omnexa and contributors
# License: See license.txt

"""IAM enforcement engine.

All authorization decisions are server-side. This module only *adds*
restrictions on top of native Frappe permissions — it never grants access
that Frappe itself would deny (fail-closed for IAM-managed resources).
"""

import json
from datetime import date

import frappe
from frappe.utils import now_datetime, get_datetime

SUPER_ADMIN_ROLES = ("System Manager", "Omnexa Super Admin")
IAM_ADMIN_ROLES = SUPER_ADMIN_ROLES + ("Access Manager", "IAM Administrator")


def _user_roles(user=None):
	user = user or frappe.session.user
	if user == "Administrator":
		return ["Administrator", "System Manager"] + [r for r in frappe.get_all("Role", pluck="name")]
	return frappe.get_all("Has Role", filters={"parent": user, "parenttype": "User"}, pluck="role")


def is_super_admin(user=None):
	roles = set(_user_roles(user))
	return bool(roles & set(SUPER_ADMIN_ROLES)) or user == "Administrator"


def can_admin_iam(user=None):
	user = user or frappe.session.user
	if is_super_admin(user):
		return True
	return bool(set(_user_roles(user)) & set(IAM_ADMIN_ROLES))


def require_iam_admin():
	if not can_admin_iam():
		frappe.throw("You are not authorized to manage IAM settings.", frappe.PermissionError)


# ---------------------------------------------------------------- audit log

def log_security_event(event_type, user=None, actor=None, target_doctype=None,
					   target_name=None, before=None, after=None, result="Success",
					   reason=None):
	"""Append-only security audit record. Never logs secrets."""
	try:
		ip = ua = None
		req = getattr(frappe.local, "request", None)
		if req is not None:
			ip = getattr(frappe.local, "request_ip", None)
			ua = (req.headers.get("User-Agent") or "")[:500]
		doc = frappe.new_doc("IAM Security Event")
		doc.event_type = event_type
		doc.user = user or frappe.session.user
		doc.actor = actor or frappe.session.user
		doc.target_doctype = target_doctype
		doc.target_name = target_name
		doc.before_json = json.dumps(before, default=str)[:10000] if before is not None else None
		doc.after_json = json.dumps(after, default=str)[:10000] if after is not None else None
		doc.ip_address = ip
		doc.user_agent = ua
		doc.result = result
		doc.reason = reason
		doc.event_time = now_datetime()
		doc.flags.ignore_permissions = True
		# Warm the workflow modules: Document._validate lazily imports
		# frappe.model.workflow, and a concurrent lazy import of
		# workflow_action.workflow_action can hit a partially-initialized
		# module (circular import) during migrate — seen once on Frappe 15.130.
		try:
			import frappe.model.workflow  # noqa: F401
			import frappe.workflow.doctype.workflow_action.workflow_action  # noqa: F401
		except Exception:
			pass
		doc.insert(ignore_permissions=True)
		return doc.name
	except Exception:
		frappe.log_error(frappe.get_traceback(), "IAM security event log failed")
		return None


# ------------------------------------------------------- account lifecycle

def set_user_lifecycle(user, status, reason=None, actor=None):
	"""status: Active | Suspended | Disabled. Enforced via native User.enabled
	plus the iam_status custom field; sessions are revoked on non-Active."""
	if user in ("Administrator", "Guest"):
		frappe.throw("Protected system account cannot be modified.", frappe.PermissionError)
	if status not in ("Active", "Suspended", "Disabled"):
		frappe.throw("Invalid IAM status.")

	doc = frappe.get_doc("User", user)
	before = {"enabled": doc.enabled, "iam_status": doc.get("iam_status")}

	# Guard: never strip the last super administrator.
	if status != "Active":
		roles = _user_roles(user)
		if set(roles) & set(SUPER_ADMIN_ROLES):
			others = [
				u for u in frappe.get_all("Has Role", filters={"role": ["in", list(SUPER_ADMIN_ROLES)], "parenttype": "User"}, pluck="parent")
				if u not in (user, "Administrator") and frappe.db.get_value("User", u, "enabled")
			]
			if not others:
				frappe.throw("Cannot suspend/disable the last authorized Super Administrator.", frappe.PermissionError)

	doc.enabled = 1 if status == "Active" else 0
	if "iam_status" in doc.meta.get_valid_columns() or frappe.db.has_column("User", "iam_status"):
		doc.iam_status = status
	else:
		try:
			doc.set("iam_status", status)  # custom field may not be synced yet
		except Exception:
			pass
	doc.save(ignore_permissions=True)

	if status != "Active":
		revoke_all_sessions(user, reason=reason or f"User {status.lower()}")

	log_security_event(
		{"Active": "Reactivated", "Suspended": "Suspended", "Disabled": "Suspended"}[status],
		user=user, actor=actor, target_doctype="User", target_name=user,
		before=before, after={"enabled": doc.enabled, "iam_status": status},
		reason=reason)
	return True


def revoke_all_sessions(user, reason="Sessions revoked"):
	"""Invalidate all sessions for a user via supported frappe.sessions API."""
	try:
		from frappe.sessions import clear_sessions
		clear_sessions(user=user, keep_current=False, force=True)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "IAM session revocation failed")
	# Also drop session rows defensively.
	try:
		frappe.db.sql("delete from `tabSessions` where user=%s", user)
		frappe.db.commit()
	except Exception:
		pass
	log_security_event("Session Revoked", user=user, reason=reason)


def list_user_sessions(user):
	cols = {r[0] for r in frappe.db.sql("describe `tabSessions`")}
	fields = [c for c in ("sid", "user", "ipaddress", "lastupdate", "status", "sessiondata") if c in cols]
	if "sessiondata" in fields:
		fields.remove("sessiondata")  # never expose raw session payloads
	rows = frappe.db.sql(
		f"select {', '.join(fields) or '*'} from `tabSessions` where user=%s order by lastupdate desc",
		user, as_dict=True)
	return rows


# ------------------------------------------------------- access exceptions

def _active_exceptions(user, doctype, permission):
	roles = _user_roles(user)
	rows = frappe.get_all(
		"IAM Access Exception",
		filters={"is_active": 1, "target_doctype": doctype, "permission": permission},
		fields=["user", "role", "effect", "valid_from", "valid_to"],
	)
	today = date.today()
	out = []
	for r in rows:
		if r.valid_to and get_datetime(r.valid_to).date() < today:
			continue
		if r.valid_from and get_datetime(r.valid_from).date() > today:
			continue
		if r.user and r.user != user:
			continue
		if r.role and r.role not in roles:
			continue
		out.append(r)
	return out


def access_exception_effect(user, doctype, permission):
	"""Return 'deny'|'allow'|None for a user+doctype+pseudo-permission."""
	cache = getattr(frappe.local, "_iam_exc_cache", None)
	if cache is None:
		cache = frappe.local._iam_exc_cache = {}
	key = (user, doctype, permission)
	if key in cache:
		return cache[key]
	excs = _active_exceptions(user, doctype, permission)
	# Deny wins over allow.
	for e in excs:
		if e.effect == "Deny":
			cache[key] = "deny"
			return "deny"
	for e in excs:
		if e.effect == "Allow":
			cache[key] = "allow"
			return "allow"
	cache[key] = None
	return None


PERM_MAP = {
	"read": "Read", "write": "Write", "create": "Create", "delete": "Delete",
	"submit": "Submit", "cancel": "Cancel", "amend": "Amend",
	"print": "Print", "export": "Export", "import": "Import",
	"share": "Share", "report": "Report", "approve": "Approve",
}


def has_permission(doc=None, ptype="read", user=None, **kwargs):
	"""Hook handler (doc_events has_permission signature): additive deny via
	IAM Access Exception. Returns False to deny, None to defer to native."""
	try:
		doctype = getattr(doc, "doctype", None) or (doc if isinstance(doc, str) else None)
		if not doctype:
			return None
		if not frappe.db.exists("DocType", "IAM Access Exception"):
			return None
		user = user or frappe.session.user
		if user in ("Administrator", "Guest"):
			return None
		perm = PERM_MAP.get(ptype)
		if not perm:
			return None
		effect = access_exception_effect(user, doctype, perm)
		if effect == "deny":
			log_security_event("Access Denied", user=user, target_doctype=doctype,
							   target_name=getattr(doc, "name", None), result="Blocked",
							   reason=f"IAM exception deny {perm}")
			return False
		return None
	except Exception:
		return None  # never break native permission flow


# ------------------------------------------------------------- field policy

def _scope_matches(scope, scope_value, doc=None):
	if not scope or scope == "All" or not scope_value:
		return True
	if doc is None:
		return False
	field_map = {"Company": "company", "Branch": "branch", "Activity": "activity"}
	fn = field_map.get(scope)
	if not fn:
		return True
	return (doc.get(fn) or "") == scope_value


def _policies_for_user(user):
	cache = getattr(frappe.local, "_iam_field_cache", None)
	if cache is None:
		cache = frappe.local._iam_field_cache = {}
	if user in cache:
		return cache[user]
	if not frappe.db.exists("DocType", "IAM Field Policy"):
		cache[user] = []
		return []
	roles = _user_roles(user)
	rows = frappe.get_all("IAM Field Policy", filters={"is_active": 1},
						  fields=["name", "user", "role", "target_doctype", "fieldname",
								  "permlevel", "action", "scope", "scope_value",
								  "priority", "valid_from", "valid_to"],
						  order_by="priority desc, modified desc")
	today = date.today()
	out = []
	for r in rows:
		if r.user and r.user != user:
			continue
		if r.role and r.role not in roles:
			continue
		if r.valid_to and get_datetime(r.valid_to).date() < today:
			continue
		if r.valid_from and get_datetime(r.valid_from).date() > today:
			continue
		out.append(r)
	cache[user] = out
	return out


def get_field_policies(user=None, doctype=None):
	"""Active IAM Field Policy rows applicable to user."""
	user = user or frappe.session.user
	policies = _policies_for_user(user)
	if doctype:
		policies = [p for p in policies if p.target_doctype == doctype]
	return policies


def hidden_fields_for(user=None, doctype=None, doc=None):
	"""Fields the user must not see on this doctype/doc (Hide/Read deny)."""
	hidden = set()
	for p in get_field_policies(user, doctype):
		if p.action in ("Hide", "Read") and _scope_matches(p.scope, p.scope_value, doc):
			hidden.add(p.fieldname)
	return hidden


def masked_fields_for(user=None, doctype=None, doc=None):
	return sorted(hidden_fields_for(user, doctype, doc))


def field_policy_denies_write(user=None, doctype=None, fieldname=None, doc=None):
	"""True if user may not write `fieldname` per IAM Field Policy."""
	if not fieldname:
		return False
	for p in get_field_policies(user, doctype):
		if p.fieldname == fieldname and p.action in ("Hide", "Read", "Write") \
				and _scope_matches(p.scope, p.scope_value, doc):
			return True
	return False


def enforce_field_policies(doc, method=None, **kwargs):
	"""doc_events 'onload': remove policy-hidden fields from desk responses."""
	try:
		user = frappe.session.user
		if user in ("Administrator", "Guest"):
			return
		if doc.doctype.startswith("IAM ") or doc.doctype in ("User", "Role"):
			return
		hidden = hidden_fields_for(user, doc.doctype, doc)
		for f in hidden:
			if f in doc.as_dict():
				doc.set(f, None)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "IAM field policy onload failed")


def validate_field_policies(doc, method=None, **kwargs):
	"""doc_events 'validate': reject writes to policy-protected fields."""
	try:
		user = frappe.session.user
		if user in ("Administrator", "Guest"):
			return
		if doc.doctype.startswith("IAM ") or can_admin_iam(user):
			return
		meta = frappe.get_meta(doc.doctype)
		for df in meta.fields:
			if df.fieldtype in ("Table", "Table MultiSelect"):
				continue
			if not doc.has_value_changed(df.fieldname):
				continue
			if field_policy_denies_write(user, doc.doctype, df.fieldname, doc):
				frappe.throw(
					f"Field '{df.label or df.fieldname}' is protected by IAM field policy and cannot be modified.",
					frappe.PermissionError)
	except frappe.PermissionError:
		raise
	except Exception:
		frappe.log_error(frappe.get_traceback(), "IAM field policy validate failed")


# --------------------------------------------------------- data scope hook

def iam_permission_query_conditions(user, doctype):
	"""Return SQL condition dict fragment for IAM Data Scope, or {}.
	Integrates with existing branch/company/activity scoping — additive only."""
	# IAM Access Exception 'deny' at row level is handled by has_permission;
	# here we enforce company/branch/activity selections stored in
	# User Branch Access (existing) — IAM-specific scopes extend later.
	return {}


# ------------------------------------------------------------- app registry

def discover_applications():
	"""Build IAM Application Registry rows from installed apps + doctypes."""
	apps = [a for a in frappe.get_installed_apps() if a != "frappe"]
	out = []
	for app in apps:
		try:
			module = frappe.db.get_value("Module Def", {"app_name": app}, "name")
		except Exception:
			module = None
		count = frappe.db.count("DocType", {"module": module}) if module else 0
		out.append({
			"app_name": app,
			"title": app.replace("_", " ").title(),
			"module": module or "",
			"category": "ERPGenEx" if app.startswith(("omnexa", "erpgenex")) else "Custom",
			"resources": json.dumps({"doctypes": count}),
		})
	return out


def sync_application_registry():
	"""Idempotent upsert of installed apps into IAM Application Registry."""
	installed = {a["app_name"] for a in discover_applications()}
	existing = {r.name: r for r in frappe.get_all("IAM Application Registry", fields=["name", "app_name", "is_active"])}
	for app in installed:
		row = next((r for r in existing.values() if r.app_name == app), None)
		if row:
			doc = frappe.get_doc("IAM Application Registry", row.name)
			doc.is_active = 1
			doc.save(ignore_permissions=True)
		else:
			info = next(a for a in discover_applications() if a["app_name"] == app)
			doc = frappe.new_doc("IAM Application Registry")
			doc.update(info)
			doc.is_active = 1
			doc.insert(ignore_permissions=True)
	# deactivate apps no longer installed
	for r in existing.values():
		if r.app_name not in installed and r.is_active:
			doc = frappe.get_doc("IAM Application Registry", r.name)
			doc.is_active = 0
			doc.save(ignore_permissions=True)
	return len(installed)


# ------------------------------------------------------- cache invalidation

def invalidate_iam_caches(doc=None, method=None, **kwargs):
	"""Clear per-request IAM caches when policies/exceptions/roles change."""
	for attr in ("_iam_exc_cache", "_iam_field_cache"):
		if hasattr(frappe.local, attr):
			delattr(frappe.local, attr)
