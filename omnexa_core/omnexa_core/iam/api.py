# Copyright (c) 2026, Omnexa and contributors
# License: See license.txt

"""Whitelisted IAM API — powers the IAM console UI. All endpoints are
permission-gated; read endpoints are available to IAM admins."""

import frappe
from frappe import _
from frappe.utils import now_datetime, add_days, getdate

from omnexa_core.omnexa_core.iam import engine


def _require_admin():
	engine.require_iam_admin()


# ------------------------------------------------------------------ users

@frappe.whitelist()
def iam_user_list(search=None, role=None, status=None, company=None, branch=None,
				 limit_start=0, limit_page_length=50):
	"""User list enriched with IAM columns for the console Users tab."""
	_require_admin()
	filters = {}
	fields = ["name", "full_name", "email", "first_name", "last_name", "user_type",
			  "enabled", "last_login", "creation", "username"]
	for f in ("iam_status", "employee", "department", "designation"):
		if frappe.db.has_column("User", f):
			fields.append(f)
	rows = frappe.get_all("User", filters=filters, fields=fields,
						  or_filters={
							  "name": ["like", f"%{search}%"],
							  "email": ["like", f"%{search}%"],
							  "full_name": ["like", f"%{search}%"],
						  } if search else None,
						  limit_start=int(limit_start),
						  limit_page_length=int(limit_page_length))
	# roles per user
	role_map = {}
	for r in frappe.get_all("Has Role", filters={"parenttype": "User"},
						   fields=["parent", "role"]):
		role_map.setdefault(r.parent, []).append(r.role)
	# branch access
	branch_map = {}
	if frappe.db.exists("DocType", "User Branch Access"):
		for r in frappe.get_all("User Branch Access", fields=["user", "branch"]):
			branch_map.setdefault(r.user, []).append(r.branch)

	out = []
	for u in rows:
		roles = role_map.get(u.name, [])
		out.append({
			"name": u.name, "full_name": u.full_name, "email": u.email,
			"user_type": u.user_type, "enabled": u.enabled,
			"iam_status": getattr(u, "iam_status", None) or ("Active" if u.enabled else "Disabled"),
			"last_login": str(u.last_login) if u.last_login else None,
			"creation": str(u.creation),
			"roles": roles,
			"branches": branch_map.get(u.name, []),
			"employee": getattr(u, "employee", None),
			"department": getattr(u, "department", None),
			"designation": getattr(u, "designation", None),
		})
	if role:
		out = [u for u in out if role in u["roles"]]
	if status:
		out = [u for u in out if u["iam_status"] == status]
	return {"users": out, "count": len(out)}


@frappe.whitelist()
def iam_set_user_status(user, status, reason=None):
	_require_admin()
	engine.set_user_lifecycle(user, status, reason=reason)
	frappe.db.commit()
	return {"ok": True, "user": user, "status": status}


@frappe.whitelist()
def iam_revoke_sessions(user, reason=None):
	_require_admin()
	engine.revoke_all_sessions(user, reason=reason or "Manual revocation")
	frappe.db.commit()
	return {"ok": True}


@frappe.whitelist()
def iam_list_sessions(user=None):
	_require_admin()
	if user:
		return {"sessions": engine.list_user_sessions(user)}
	cols = {r[0] for r in frappe.db.sql("describe `tabSessions`")}
	fields = [c for c in ("sid", "user", "ipaddress", "lastupdate", "status") if c in cols]
	rows = frappe.db.sql(
		f"select {', '.join(fields) or '*'} from `tabSessions` order by lastupdate desc limit 500",
		as_dict=True)
	return {"sessions": rows}


@frappe.whitelist()
def iam_security_events(event_type=None, user=None, result=None,
						limit_start=0, limit_page_length=100):
	_require_admin()
	filters = {}
	if event_type:
		filters["event_type"] = event_type
	if user:
		filters["user"] = user
	if result:
		filters["result"] = result
	return {"events": frappe.get_all(
		"IAM Security Event", filters=filters,
		fields=["name", "event_type", "user", "actor", "target_doctype", "target_name",
				"ip_address", "result", "reason", "event_time"],
		order_by="event_time desc",
		limit_start=int(limit_start), limit_page_length=int(limit_page_length))}


@frappe.whitelist()
def iam_dashboard():
	_require_admin()
	users = frappe.get_all("User", filters={"enabled": 1, "user_type": "System User"}, pluck="name")
	suspended = frappe.db.count("User", {"enabled": 0}) if frappe.db.has_column("User", "iam_status") else 0
	try:
		suspended = frappe.db.sql(
			"select count(*) from `tabUser` where enabled=0 and user_type='System User'")[0][0]
	except Exception:
		suspended = 0
	sessions = frappe.db.sql("select count(*) from `tabSessions`")[0][0]
	failed = frappe.db.count("Activity Log",
							 {"operation": "Login", "status": "Failed"}) \
		if frappe.db.exists("DocType", "Activity Log") else 0
	perms_changed = frappe.db.count("Access Change Log") if frappe.db.exists("DocType", "Access Change Log") else 0
	security_events = frappe.db.count("IAM Security Event") if frappe.db.exists("DocType", "IAM Security Event") else 0
	return {
		"total_users": len(users) + suspended,
		"active_users": len(users),
		"suspended_users": suspended,
		"active_sessions": sessions,
		"failed_logins": failed,
		"permission_changes": perms_changed,
		"security_events": security_events,
	}


# ------------------------------------------------------- role templates

@frappe.whitelist()
def iam_role_templates(category=None):
	_require_admin()
	filters = {}
	if category:
		filters["category"] = category
	fields = ["name", "template_code", "title", "title_ar", "description", "category",
			  "is_system", "version", "color", "roles"]
	return {"templates": frappe.get_all("Role Template", filters=filters,
									  fields=fields, order_by="category, title")}


@frappe.whitelist()
def iam_apply_template(template_code, users):
	"""Apply a role template to one or more users (comma-separated or list)."""
	_require_admin()
	from omnexa_core.omnexa_core.access_mgmt.api import apply_role_template
	if isinstance(users, str):
		users = [u.strip() for u in users.split(",") if u.strip()]
	results = []
	for u in users:
		try:
			apply_role_template(template_code, u)
			results.append({"user": u, "ok": True})
		except Exception as e:
			results.append({"user": u, "ok": False, "error": str(e)[:300]})
	return {"results": results}


# ----------------------------------------------------- app registry

@frappe.whitelist()
def iam_applications(sync=False):
	_require_admin()
	if sync or frappe.flags.in_test:
		engine.sync_application_registry()
	return {"applications": frappe.get_all(
		"IAM Application Registry",
		fields=["name", "app_name", "title", "module", "category", "is_active", "version"],
		order_by="app_name")}


# -------------------------------------------------------- field policies

@frappe.whitelist()
def iam_field_policies(target_doctype=None):
	_require_admin()
	filters = {}
	if target_doctype:
		filters["target_doctype"] = target_doctype
	return {"policies": frappe.get_all(
		"IAM Field Policy", filters=filters,
		fields=["name", "policy_name", "user", "role", "target_doctype", "fieldname",
				"permlevel", "action", "scope", "scope_value", "priority",
				"is_active", "valid_from", "valid_to", "reason"],
		order_by="target_doctype, fieldname")}


@frappe.whitelist()
def iam_doctype_fields(doctype):
	"""Field list for the permission/field-policy designers."""
	_require_admin()
	meta = frappe.get_meta(doctype)
	return {"fields": [{"fieldname": f.fieldname, "label": f.label,
						"fieldtype": f.fieldtype, "permlevel": f.permlevel}
					   for f in meta.fields
					   if f.fieldtype not in ("Section Break", "Column Break", "Tab Break",
										   "HTML", "Button", "Fold")],
			"permissions": frappe.permissions.get_doc_permissions(meta, user=frappe.session.user)}


# -------------------------------------------------------- access review

@frappe.whitelist()
def iam_access_reviews():
	_require_admin()
	return {"reviews": frappe.get_all(
		"IAM Access Review",
		fields=["name", "review_name", "period_from", "period_to", "company",
				"status", "reviewer", "completed_at"],
		order_by="modified desc")}


@frappe.whitelist()
def iam_start_access_review(review_name, period_from, period_to, company=None):
	"""Create an access review and auto-populate items with risk findings."""
	_require_admin()
	doc = frappe.new_doc("IAM Access Review")
	doc.review_name = review_name
	doc.period_from = period_from
	doc.period_to = period_to
	doc.company = company
	doc.status = "In Progress"
	doc.reviewer = frappe.session.user
	# populate: all enabled system users with findings
	cutoff = add_days(getdate(), -90)
	for u in frappe.get_all("User", filters={"enabled": 1, "user_type": "System User"},
						   fields=["name", "last_login"]):
		findings = []
		if not u.last_login or getdate(u.last_login) < cutoff:
			findings.append("Inactive >90 days")
		roles = frappe.get_all("Has Role", filters={"parent": u.name, "parenttype": "User"}, pluck="role")
		if set(roles) & {"System Manager", "Accounts Manager", "Sales Manager"}:
			findings.append("Privileged roles: " + ", ".join(sorted(set(roles))))
		item = doc.append("items", {
			"user": u.name,
			"findings": "; ".join(findings) or "No findings",
			"status": "Pending" if findings else "Approved",
		})
	doc.insert(ignore_permissions=True)
	frappe.db.commit()
	return {"ok": True, "name": doc.name, "items": len(doc.items or [])}


# ------------------------------------------------------------- settings

@frappe.whitelist()
def iam_settings():
	_require_admin()
	vals = {}
	for key in ("iam_require_mfa", "iam_session_timeout_hours", "iam_max_sessions"):
		vals[key] = frappe.db.get_default(key)
	return {"settings": vals}


@frappe.whitelist()
def iam_set_setting(key, value):
	_require_admin()
	allowed = {"iam_require_mfa", "iam_session_timeout_hours", "iam_max_sessions"}
	if key not in allowed:
		frappe.throw("Unknown IAM setting.")
	frappe.db.set_default(key, value)
	frappe.db.commit()
	return {"ok": True}


# ------------------------------------------------- permission simulation

@frappe.whitelist()
def iam_simulate_user(user, doctype, ptype="read"):
	"""Effective access preview: native perms + IAM exceptions."""
	_require_admin()
	meta = frappe.get_meta(doctype)
	native = frappe.has_permission(doctype, ptype, user=user)
	effect = engine.access_exception_effect(user, doctype, engine.PERM_MAP.get(ptype, ""))
	effective = native
	if effect == "deny":
		effective = False
	return {"user": user, "doctype": doctype, "ptype": ptype,
			"native": bool(native), "iam_effect": effect,
			"effective": bool(effective)}


@frappe.whitelist()
def iam_approval_requirement(doctype, name=None, amount=None):
	"""Evaluate IAM Approval Policies for a transaction. Returns required
	approval level(s) or none. Enforcement is advisory here — workflows may
	call this before submit."""
	_require_admin()
	filters = {"is_active": 1, "transaction_type": doctype}
	policies = frappe.get_all("IAM Approval Policy", filters=filters,
							  fields=["name", "role", "user", "company", "branch",
									  "activity", "min_amount", "max_amount",
									  "approval_level"],
							  order_by="approval_level")
	if amount is None and name:
		amount = frappe.db.get_value(doctype, name, "grand_total") \
			or frappe.db.get_value(doctype, name, "total") \
			or frappe.db.get_value(doctype, name, "amount")
	out = []
	for p in policies:
		if p.min_amount is not None and amount is not None and amount < p.min_amount:
			continue
		if p.max_amount is not None and amount is not None and amount > p.max_amount:
			continue
		out.append({"policy": p.name, "level": p.approval_level,
					"role": p.role, "user": p.user, "amount": amount})
	return {"doctype": doctype, "amount": amount, "required": out}
