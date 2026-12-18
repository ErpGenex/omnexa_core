# Copyright (c) 2026, ErpGenex and contributors
# License: MIT

"""Retail POS — in-screen Item CRUD with full master data."""

from __future__ import annotations

from typing import Any

import frappe
from frappe import _
from frappe.utils import cint, flt

ITEM_FIELDS = [
	"name",
	"item_code",
	"item_name",
	"item_name_ar",
	"item_description",
	"product_type",
	"company",
	"stock_uom",
	"classification_code",
	"barcode",
	"disabled",
	"is_sales_item",
	"show_in_retail_pos",
	"default_sales_account",
	"is_purchase_item",
	"standard_purchase_rate",
	"default_purchase_account",
	"is_stock_item",
	"current_stock_qty",
	"default_warehouse",
	"reorder_level",
	"safety_stock",
	"valuation_method",
	"has_batch_no",
	"has_serial_no",
	"inventory_control_account",
	"manufacturing_role",
	"can_be_manufactured",
	"requires_dynamic_composition",
	"default_expense_account",
	"item_cost_center",
	"qr_code",
]


def _get_item_selling_rate(item_code: str) -> float:
	"""Selling rate: Item Price list when present, else Item.standard_selling_rate.

	The omnexa_accounting ``Item Price`` DocType uses ``item`` / ``price_rate``
	(not ERPNext's ``item_code`` / ``price_list_rate``). Resolve the item field
	and rate field from DocType meta so the lookup works on any schema.
	"""
	if not item_code:
		return 0.0
	try:
		if frappe.db.exists("DocType", "Item Price"):
			meta = frappe.get_meta("Item Price")
			item_field = "item_code" if meta.has_field("item_code") else ("item" if meta.has_field("item") else None)
			rate_field = (
				"price_list_rate"
				if meta.has_field("price_list_rate")
				else ("price_rate" if meta.has_field("price_rate") else None)
			)
			if item_field and rate_field:
				price_lists = frappe.get_all(
					"Item Price",
					filters={item_field: item_code, "disabled": 0},
					fields=["name", "price_list", "valid_from"],
					order_by="valid_from desc",
					limit_page_length=20,
				)
				if price_lists:
					def _is_selling(pl):
						pl = (pl or "").lower()
						return "sell" in pl or "retail" in pl or pl in ("standard", "standard price")

					selling = [p for p in price_lists if _is_selling(p.price_list)]
					chosen = (selling or price_lists)[0]
					rate = frappe.db.get_value("Item Price", chosen.name, rate_field)
					if rate:
						return flt(rate)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: retail item selling rate lookup")
	return flt(frappe.db.get_value("Item", item_code, "standard_selling_rate") or 0.0)


def _item_row(doc) -> dict[str, Any]:
	return {
		"name": doc.name,
		"item_code": doc.item_code,
		"item_name": doc.item_name,
		"item_name_ar": getattr(doc, "item_name_ar", None),
		"product_type": doc.product_type,
		"barcode": getattr(doc, "barcode", None),
		"standard_selling_rate": _get_item_selling_rate(doc.item_code),
		"is_sales_item": cint(doc.is_sales_item),
		"show_in_retail_pos": cint(getattr(doc, "show_in_retail_pos", 0)),
		"disabled": cint(doc.disabled),
		"default_warehouse": getattr(doc, "default_warehouse", None)}


@frappe.whitelist()
def get_retail_items_for_manager(product_type: str | None = None, search: str | None = None):
	filters: dict[str, Any] = {"disabled": 0
	}
	if product_type and product_type not in ("All", "الكل", "Offers"):
		type_map = {
			"Product": "Traditional Product",
			"Service": "Service",
			"Raw Material": "Raw Material",
			"Consumable": "Consumable",
			"Bundle": "Kit"
	}
		pt = type_map.get(product_type) or product_type
		if pt in type_map.values() or pt in type_map:
			filters["product_type"] = pt
	rows = frappe.get_all(
		"Item",
		filters=filters,
		fields=["name", "item_code", "item_name", "item_name_ar", "product_type", "barcode", "is_sales_item", "disabled", "default_warehouse"],
		order_by="item_name asc",
		limit_page_length=500,
	)
	# Add selling rate from Item Price for each row
	for row in rows:
		row["standard_selling_rate"] = _get_item_selling_rate(row.item_code)
	if search:
		term = search.strip().lower()
		rows = [
			r
			for r in rows
			if term in (r.item_name or "").lower()
			or term in (r.item_code or "").lower()
			or term in (r.get("barcode") or "").lower()
		]
	return rows


@frappe.whitelist()
def get_retail_item_detail(name: str):
	frappe.has_permission("Item", "read", throw=True)
	if not frappe.db.exists("Item", name):
		frappe.throw(_("Item not found."))
	doc = frappe.get_doc("Item", name)
	out = {f: getattr(doc, f, None) for f in ITEM_FIELDS if hasattr(doc, f) or f in ITEM_FIELDS}
	out["name"] = doc.name
	return out


@frappe.whitelist()
def save_retail_item(data: str | dict):
	payload = frappe.parse_json(data) if isinstance(data, str) else data
	if not payload:
		frappe.throw(_("No data provided."))
	name = payload.get("name")
	if name and frappe.db.exists("Item", name):
		doc = frappe.get_doc("Item", name)
	else:
		doc = frappe.new_doc("Item")
	for field in ITEM_FIELDS:
		if field == "name":
			continue
		if field in payload:
			doc.set(field, payload[field])
	if not doc.company:
		from omnexa_core.omnexa_core.retail_pos_invoicing import resolve_retail_pos_company_branch

		doc.company, _branch = resolve_retail_pos_company_branch()
	if not doc.stock_uom:
		doc.stock_uom = frappe.db.get_single_value("Stock Settings", "default_uom") or "Nos"
	if hasattr(doc, "show_in_retail_pos") and cint(doc.is_sales_item) and "show_in_retail_pos" not in payload:
		doc.show_in_retail_pos = 1
	doc.flags.ignore_permissions = True
	if doc.name:
		doc.save()
	else:
		doc.insert()
	return get_retail_item_detail(doc.name)


@frappe.whitelist()
def toggle_retail_item_active(name: str, disabled: int = 0):
	frappe.has_permission("Item", "write", throw=True)
	doc = frappe.get_doc("Item", name)
	doc.disabled = cint(disabled)
	doc.flags.ignore_permissions = True
	doc.save()
	return {"name": doc.name, "disabled": doc.disabled
	}
