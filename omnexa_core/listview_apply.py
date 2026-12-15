# -*- coding: utf-8 -*-
"""
Apply ERPGenex List View column profiles to Frappe List View Settings.

Safe, metadata-driven, idempotent. Only writes columns that correspond to
real, column-eligible DocFields. Preserves any pre-existing custom columns
by appending them after the curated ones. Enables user column editing
(allow_edit) so each user can personalize without touching business data.

Usage (inside bench):
    bench --site <site> execute omnexa_core.listview_apply.apply_all
    bench --site <site> execute omnexa_core.listview_apply.apply_doctype --kwargs "{'doctype':'Sales Invoice'}"
"""

import json

import frappe
from frappe import _

from omnexa_core.listview_profiles import (
    DOCTYPES,
    STATUS_CANDIDATES,
    DATE_CANDIDATES,
    LINK_CANDIDATES,
    AMOUNT_CANDIDATES,
    CONTEXT_FIELDS,
    BAD_FIELD_TYPES,
    SKIP_FIELDNAMES,
    MAX_VISIBLE_FIELDS,
    MIN_VISIBLE_FIELDS,
    get_profile,
    all_profile_doctypes,
)

# Cap the number of stored column entries (extras live in the column menu).
MAX_STORED_FIELDS = 16


def _meta(doctype):
    return frappe.get_meta(doctype)


def _is_column_field(df):
    """Return True if a DocField can be rendered as a list column."""
    if not df or df.fieldname in SKIP_FIELDNAMES:
        return False
    if df.fieldtype in BAD_FIELD_TYPES:
        return False
    # never expose password / hidden-by-default sensitive columns
    if df.fieldtype == "Password":
        return False
    return True


def _field_label(meta, fieldname):
    df = meta.get_field(fieldname)
    if df and df.label:
        return df.label
    # fallback: humanize fieldname
    return fieldname.replace("_", " ").title()


def _detect_status_field(meta):
    """Pick the best status/state field present on the DocType."""
    for cand in STATUS_CANDIDATES:
        df = meta.get_field(cand)
        if df and _is_column_field(df):
            return cand
    return None


def _auto_columns(meta):
    """Generic intelligent fallback: build a sensible column set for any
    DocType by scanning its *actual* fields and classifying them by
    fieldtype. Works for every DocType regardless of custom field naming.

    Priority: status/state -> context (company/branch/activity) -> party &
    master links -> dates -> amounts -> descriptive text.
    """
    cols = []
    seen = set()

    def add(fn):
        if fn and fn not in seen and _is_column_field(meta.get_field(fn)):
            cols.append(fn)
            seen.add(fn)

    # ---- gather field lists by type -------------------------------------
    status_fields, link_fields, date_fields, amount_fields, text_fields = \
        [], [], [], [], []

    for df in meta.fields:
        fn = df.fieldname
        if fn in SKIP_FIELDNAMES or fn in seen:
            continue
        if not _is_column_field(df):
            continue
        ft = df.fieldtype

        if fn in STATUS_CANDIDATES or (
                ft == "Select" and any(k in (df.options or "").lower()
                                       for k in ("draft", "submitted",
                                                 "cancelled", "open",
                                                 "closed", "pending"))):
            status_fields.append(fn)
        elif fn in CONTEXT_FIELDS:
            pass  # handled explicitly below
        elif ft == "Link":
            link_fields.append(fn)
        elif ft == "Date":
            date_fields.append(fn)
        elif ft in ("Currency", "Float", "Int", "Percent"):
            amount_fields.append(fn)
        elif ft in ("Data", "Small Text", "Text", "Read Only",
                    "Dynamic Link"):
            text_fields.append(fn)

    # 1. status / workflow state first
    for cand in STATUS_CANDIDATES:
        if cand in status_fields or meta.get_field(cand):
            df = meta.get_field(cand)
            if df and _is_column_field(df):
                add(cand)
                break
    if not any(f in cols for f in status_fields):
        for fn in status_fields[:1]:
            add(fn)

    # 2. org context
    for fn in CONTEXT_FIELDS:
        add(fn)

    # 3. descriptive / party-ish link or text (best single identifier)
    for pref in ("customer", "supplier", "party", "employee", "patient",
                 "student", "lead", "owner", "user", "member"):
        for fn in link_fields + text_fields:
            if fn.startswith(pref):
                add(fn)
                break
        if len([c for c in cols if c not in CONTEXT_FIELDS]) >= 1:
            break

    # 4. remaining links (up to 3 total incl. context)
    for fn in link_fields:
        add(fn)
        if sum(1 for c in cols if meta.get_field(c)
               and meta.get_field(c).fieldtype == "Link") >= 4:
            break

    # 5. dates (up to 2)
    for fn in date_fields:
        add(fn)
        if len([c for c in cols
                if meta.get_field(c) and meta.get_field(c).fieldtype
                == "Date"]) >= 2:
            break

    # 6. amounts / numerics (up to 3)
    for fn in amount_fields:
        add(fn)
        if len([c for c in cols
                if meta.get_field(c) and meta.get_field(c).fieldtype
                in ("Currency", "Float", "Int", "Percent")]) >= 3:
            break

    # 7. a descriptive text field for readability (title/name/subject)
    for pref in ("title", "name", "subject", "description", "party_name",
                 "customer_name", "full_name", "employee_name", "item_name",
                 "project_name", "lead_name", "patient_name"):
        for fn in text_fields + link_fields:
            if fn == pref or fn.endswith("_" + pref) or fn.startswith(pref):
                add(fn)
                break
        if any(c in cols for c in
               ("title", "subject", "customer_name", "full_name")):
            break

    return cols


def _build_fields(meta, profile_columns, existing_fields):
    """Build the ordered, de-duplicated, validated column list.

    Order: status -> curated profile columns -> existing custom columns.
    Returns (ordered_fieldnames, n_primary) where n_primary is how many of
    the leading entries should be visible by default.
    """
    ordered = []
    seen = set()

    def push(fn):
        if not fn or fn in seen:
            return
        df = meta.get_field(fn)
        if df and _is_column_field(df):
            ordered.append(fn)
            seen.add(fn)

    # 1. status first (Frappe pins it anyway, but leading position is clearer)
    status = _detect_status_field(meta)
    if status:
        push(status)

    # 2. curated profile columns
    for fn in (profile_columns or []):
        push(fn)

    n_primary = len(ordered)

    # 3. preserve any pre-existing configured columns we didn't already include
    for entry in (existing_fields or []):
        if isinstance(entry, dict):
            push(entry.get("fieldname"))
        elif isinstance(entry, str):
            push(entry)

    return ordered[:MAX_STORED_FIELDS], max(n_primary, 0)


def _existing_field_count(existing_fields):
    return len(existing_fields) if isinstance(existing_fields, list) else 0


def _apply_one(doctype, use_fallback=True, commit=False, enrich_only=False):
    """Apply the column profile to a single DocType. Returns a result dict."""
    meta = _meta(doctype)

    # skip child tables, singles, and non-persisted virtual doctypes
    if meta.istable or meta.issingle:
        return {"doctype": doctype, "status": "skipped", "reason": "table/single"}

    profile = get_profile(doctype)
    profile_columns = profile.get("columns") if profile else []

    # load existing settings
    existing_fields = []
    existing = frappe.db.get_value(
        "List View Settings", doctype, ["fields", "total_fields", "allow_edit"],
        as_dict=True)
    if existing and existing.fields:
        try:
            existing_fields = json.loads(existing.fields)
        except Exception:
            existing_fields = []

    # Migrate-time mode: never touch lists that are already information-rich,
    # so user/admin column tuning is preserved across migrations.
    if enrich_only and _existing_field_count(existing_fields) >= MIN_VISIBLE_FIELDS:
        return {"doctype": doctype, "status": "skipped",
                "reason": "already rich"}

    # Auto-detected columns act as a supplement for BOTH explicit profiles and
    # the generic fallback, so a curated profile never yields a sparse list
    # when some guessed fieldnames don't exist on the DocType.
    auto = _auto_columns(meta)

    if profile_columns:
        # curated columns first, auto-detected columns fill any gaps
        ordered, n_primary = _build_fields(
            meta, list(profile_columns) + auto, existing_fields)
    elif use_fallback:
        ordered, n_primary = _build_fields(meta, auto, existing_fields)
    else:
        return {"doctype": doctype, "status": "skipped", "reason": "no profile"}

    if not ordered:
        return {"doctype": doctype, "status": "skipped", "reason": "no columns"}

    # visible count: Frappe Select only allows "" or 4..10. Clamp into range;
    # if fewer columns exist than the minimum, Frappe simply shows all of them.
    visible = min(max(n_primary, min(len(ordered), MIN_VISIBLE_FIELDS)),
                  MAX_VISIBLE_FIELDS)
    visible = min(visible, len(ordered))
    visible = max(visible, 4)          # lowest valid total_fields value
    visible = min(visible, MAX_VISIBLE_FIELDS)

    fields_payload = [
        {"fieldname": fn, "label": _field_label(meta, fn)} for fn in ordered
    ]
    new_total_fields = str(visible) if visible != 10 else "10"

    # Skip the save entirely when the stored settings already match — every
    # migrate re-runs this sweep and unconditional saves flood tabVersion.
    if (
        existing
        and existing_fields == fields_payload
        and (existing.total_fields or "") == new_total_fields
        and int(existing.allow_edit or 0) == 1
    ):
        return {"doctype": doctype, "status": "skipped", "reason": "unchanged"}

    # create or update the List View Settings doc
    if frappe.db.exists("List View Settings", doctype):
        doc = frappe.get_doc("List View Settings", doctype)
    else:
        doc = frappe.new_doc("List View Settings")
        doc.name = doctype

    doc.fields = json.dumps(fields_payload)
    doc.total_fields = new_total_fields
    # allow_edit enables the per-user column customization (spec req 7)
    doc.allow_edit = 1
    doc.save(ignore_permissions=True)

    return {
        "doctype": doctype,
        "status": "updated",
        "module": (profile or {}).get("module", "Auto"),
        "stored": len(ordered),
        "visible": visible,
    }


def apply_doctype(doctype, use_fallback=True, commit=True):
    """bench execute entry point for a single DocType."""
    res = _apply_one(doctype, use_fallback=use_fallback, commit=commit)
    if commit:
        frappe.db.commit()
    return res


def apply_all(use_fallback=True, commit=True, limit=None, enrich_only=False):
    """Apply profiles to all explicit-profile DocTypes plus (optionally)
    every other column-able DocType via the generic fallback.

    bench execute entry point.
    """
    results = {"updated": [], "skipped": [], "errors": []}

    # 1) explicit profiles first
    targets = sorted(all_profile_doctypes())
    for dt in targets:
        try:
            r = _apply_one(dt, use_fallback=False, commit=False,
                           enrich_only=enrich_only)
            (results["updated"] if r["status"] == "updated"
             else results["skipped"]).append(r)
        except Exception as e:  # noqa: BLE001
            results["errors"].append({"doctype": dt, "error": str(e)})

    # 2) fallback sweep across remaining doctypes
    if use_fallback:
        all_dt = frappe.get_all(
            "DocType",
            filters={"istable": 0, "issingle": 0},
            pluck="name",
        )
        for dt in all_dt:
            if dt in all_profile_doctypes():
                continue
            if limit and len(results["updated"]) >= limit:
                break
            try:
                r = _apply_one(dt, use_fallback=True, commit=False,
                               enrich_only=enrich_only)
                (results["updated"] if r["status"] == "updated"
                 else results["skipped"]).append(r)
            except Exception as e:  # noqa: BLE001
                results["errors"].append({"doctype": dt, "error": str(e)})

    if commit:
        frappe.db.commit()

    frappe.logger().info(
        "listview apply: updated=%d skipped=%d errors=%d",
        len(results["updated"]), len(results["skipped"]), len(results["errors"]))
    return results


def apply_listview_profiles_after_migrate():
    """after_migrate hook — enrich only sparse/missing lists so curated and
    user-tuned columns are never reset by migrations."""
    try:
        apply_all(use_fallback=True, commit=True, enrich_only=True)
    except Exception:  # noqa: BLE001
        frappe.log_error(
            frappe.get_traceback(), "listview_profiles_after_migrate")
