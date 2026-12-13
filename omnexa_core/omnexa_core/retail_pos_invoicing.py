# Copyright (c) 2026, ErpGenex and contributors
# License: MIT

"""Retail POS → Sales Invoice e-invoice bridge."""

from __future__ import annotations

from typing import Any

import frappe
from frappe import _

from omnexa_core.i18n_helpers import format_msg

WALKIN_CUSTOMER_NAME = "Retail Walk-in Customer"


def resolve_retail_pos_company_branch(user: str | None = None) -> tuple[str, str]:
	"""Resolve company/branch for POS using clinic context, view scope, and branch access."""
	from frappe.utils import cint

	from omnexa_core.omnexa_core.branch_access import (
		get_default_branch,
		get_default_company,
		user_can_access_all_branches,
	)

	user = user or frappe.session.user
	company = ""
	branch = ""

	if frappe.db.exists("Module Def", {"app_name": "omnexa_healthcare", "name": "Omnexa Healthcare"}):
		try:
			from omnexa_healthcare.api.clinic_context import get_reception_desk_context

			ctx = get_reception_desk_context()
			company = (ctx.get("company") or "").strip()
			branch = (ctx.get("branch") or "").strip()
		except Exception:
			pass

	if user_can_access_all_branches(user):
		stored_company = (frappe.defaults.get_user_default("omnexa_view_company", user) or "").strip()
		view_all = cint(frappe.defaults.get_user_default("omnexa_view_all_branches", user))
		stored_branch = (frappe.defaults.get_user_default("omnexa_view_branch", user) or "").strip()
		if stored_company:
			company = stored_company
		if not view_all and stored_branch and stored_branch not in ("__ALL__", ""):
			branch = stored_branch

	if not company:
		company = get_default_company(user) or ""
	if not branch and company:
		branch = get_default_branch(company, user) or ""

	if not company:
		frappe.throw(
			_(
				"No company is available for your user. Set a default Company in Settings, "
				"or ask an administrator to configure User Branch Access."
			),
			title=_("Retail POS"),
		)
	if not branch:
		frappe.throw(
			format_msg(
				"No branch is available for company {0}. Create a Branch or assign User Branch Access.",
				frappe.bold(company),
			),
			title=_("Retail POS"),
		)

	if not frappe.defaults.get_user_default("Company", user):
		frappe.defaults.set_user_default("Company", company, user)
	if not frappe.defaults.get_user_default("Branch", user):
		frappe.defaults.set_user_default("Branch", branch, user)

	return company, branch


def resolve_pos_profile(company: str, branch: str | None = None) -> str | None:
	filters: dict[str, Any] = {"company": company, "is_active": 1
	}
	if branch:
		filters["branch"] = branch
	return frappe.db.get_value("POS Profile", filters, "name", order_by="modified desc")


def _item_default_warehouses(item_codes: list[str]) -> list[str]:
	"""Distinct ``Item.default_warehouse`` values for the cart's stock items."""
	if not item_codes:
		return []
	rows = frappe.get_all(
		"Item",
		filters={"name": ["in", item_codes], "is_stock_item": 1},
		fields=["default_warehouse"],
	)
	return sorted({r.default_warehouse for r in rows if r.default_warehouse})


def resolve_retail_pos_warehouse(
	company: str,
	branch: str | None = None,
	pos_profile: str | None = None,
	item_codes: list[str] | None = None,
) -> str:
	"""Single warehouse every POS invoice posts stock against.

	Precedence:
	  1. unanimous ``Item.default_warehouse`` across the cart's stock items,
	  2. ``POS Profile.default_warehouse``,
	  3. company default warehouse (``inventory.positions.default_warehouse``),
	  4. first active non-group warehouse of the company.
	Throws when the company has no usable warehouse at all.
	"""
	if item_codes:
		item_whs = _item_default_warehouses(item_codes)
		if len(item_whs) == 1:
			return item_whs[0]

	if pos_profile:
		wh = frappe.db.get_value("POS Profile", pos_profile, "default_warehouse")
		if wh:
			return wh

	try:
		from omnexa_accounting.inventory.positions import default_warehouse

		wh = default_warehouse(company)
		if wh:
			return wh
	except Exception:
		pass

	wh = frappe.db.get_value(
		"Warehouse",
		{"company": company, "disabled": 0, "is_group": 0},
		"name",
		order_by="name asc",
	)
	if not wh:
		frappe.throw(
			_("No warehouse is available for company {0}. Create a Warehouse before using Retail POS.").format(company),
			title=_("Retail POS"),
		)
	return wh


def resolve_retail_pos_eta_billing_type(branch: str) -> str:
	"""Use E-Receipt or E-Invoice when the branch supports it; otherwise Regular."""
	if not frappe.get_meta("Sales Invoice").has_field("eta_billing_type"):
		return "Regular"
	try:
		from omnexa_einvoice.branch_eta import branch_einvoice_enabled, branch_ereceipt_enabled
		from omnexa_einvoice.sales_invoice_eta import (
			ETA_BILLING_EINVOICE,
			ETA_BILLING_ERECEIPT,
			ETA_BILLING_REGULAR,
		)

		if branch_ereceipt_enabled(branch):
			return ETA_BILLING_ERECEIPT
		if branch_einvoice_enabled(branch):
			return ETA_BILLING_EINVOICE
		return ETA_BILLING_REGULAR
	except ImportError:
		return "Regular"


def _default_customer_group() -> str:
	if frappe.db.exists("DocType", "Selling Settings"):
		val = frappe.db.get_single_value("Selling Settings", "customer_group")
		if val:
			return val
	return "Individual"


def _default_territory() -> str:
	if frappe.db.exists("DocType", "Selling Settings"):
		val = frappe.db.get_single_value("Selling Settings", "territory")
		if val:
			return val
	return "All Territories"


def ensure_walkin_customer(company: str) -> str:
	existing = frappe.db.get_value("Customer", {"customer_name": WALKIN_CUSTOMER_NAME, "company": company
	}, "name")
	if existing:
		return existing
	meta = frappe.get_meta("Customer")
	payload: dict[str, Any] = {
		"doctype": "Customer",
		"customer_name": WALKIN_CUSTOMER_NAME,
		"company": company
	}
	if meta.has_field("status"):
		payload["status"] = "Active"
	if meta.has_field("customer_type"):
		payload["customer_type"] = "Individual"
	if meta.has_field("customer_group"):
		payload["customer_group"] = _default_customer_group()
	if meta.has_field("territory"):
		payload["territory"] = _default_territory()
	customer = frappe.get_doc(payload)
	customer.insert(ignore_permissions=True)
	return customer.name


def dispatch_einvoice_for_sales_invoice(invoice_name: str) -> dict[str, Any]:
	if "omnexa_einvoice" not in frappe.get_installed_apps():
		return {"status": "skipped", "reason": "omnexa_einvoice not installed"
	}
	try:
		from omnexa_einvoice.sales_invoice_eta import sales_invoice_is_eta_billing

		inv = frappe.get_doc("Sales Invoice", invoice_name)
		if not sales_invoice_is_eta_billing(inv):
			return {"status": "skipped", "reason": "regular_billing"
	}

		from omnexa_einvoice.tax_engine.dispatch import dispatch_tax_for_document

		return dispatch_tax_for_document("Sales Invoice", invoice_name, branch=getattr(inv, "branch", None))
	except Exception as exc:
		frappe.log_error(frappe.get_traceback(), "Retail POS e-invoice dispatch")
		return {"status": "error", "message": str(exc)
	}


def get_einvoice_receipt_context(invoice_name: str) -> dict[str, Any]:
	out: dict[str, Any] = {"qr_image_base64": "", "uuid": "", "sales_invoice": invoice_name
	}
	if "omnexa_einvoice" not in frappe.get_installed_apps():
		return out
	try:
		from omnexa_einvoice.einvoice_print.context import get_sales_invoice_print_context

		ctx = get_sales_invoice_print_context(invoice_name)
		tax = ctx.get("tax") or {}
		out["qr_image_base64"] = tax.get("qr_image_base64") or ""
		out["uuid"] = tax.get("uuid") or ""
		out["authority_status"] = tax.get("authority_status") or tax.get("status") or ""
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Retail receipt einvoice context")
	return out
