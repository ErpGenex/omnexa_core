# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

"""Shared schedule slots/availability engine (T2.10, IS-D1).

Shared *logic only* — per-activity schedule DocTypes (Customer Schedule,
Student Schedule, Patient Schedule) remain independent. This module
provides slot generation, recurrence expansion and conflict detection
that every schedule doctype can reuse.
"""

from __future__ import annotations

import frappe
from frappe.utils import add_to_date, get_datetime, get_time, now_datetime

ACTIVE_STATUSES = ("Requested", "Confirmed", "Scheduled", "In Progress")


def _to_minutes(hhmm: str) -> int:
	h, m = str(hhmm).split(":")[:2]
	return int(h) * 60 + int(m)


def generate_daily_slots(work_date, start_time: str, end_time: str,
						 slot_minutes: int = 30,
						 breaks: list | None = None) -> list[dict]:
	"""Generate slot dicts for one day.

	``breaks``: list of (start_hhmm, end_hhmm) tuples excluded from slots.
	Returns [{"start": datetime, "end": datetime, "label": "HH:MM-HH:MM"}].
	"""
	from datetime import datetime as _dt, timedelta

	day = get_datetime(work_date).date()
	cur = _to_minutes(start_time)
	end = _to_minutes(end_time)
	break_ranges = [(_to_minutes(s), _to_minutes(e)) for s, e in (breaks or [])]

	slots = []
	while cur + slot_minutes <= end:
		slot_end = cur + slot_minutes
		in_break = any(b_start <= cur and slot_end <= b_end for b_start, b_end in break_ranges)
		if not in_break:
			s_start = _dt.combine(day, _dt.min.time()) + timedelta(minutes=cur)
			s_end = _dt.combine(day, _dt.min.time()) + timedelta(minutes=slot_end)
			slots.append({
				"start": s_start,
				"end": s_end,
				"label": f"{s_start:%H:%M}-{s_end:%H:%M}",
			})
		cur = slot_end
	return slots


def expand_recurrence(start_date, freq: str = "daily", interval: int = 1,
					  until=None, count: int | None = None) -> list:
	"""Expand a recurrence into a list of dates.

	freq: daily | weekly | monthly. Stops at ``until`` or after ``count`` dates.
	"""
	dates = []
	current = get_datetime(start_date).date()
	step = {"daily": "days", "weekly": "weeks", "monthly": "months"}.get(freq, "days")
	limit = until or add_to_date(now_datetime(), years=10)
	while len(dates) < (count or 3650):
		dates.append(current)
		if current >= get_datetime(limit).date():
			break
		current = add_to_date(current, **{step: interval}).date()
	return dates


def find_conflicts(schedule_doctype: str, slot_start, slot_end,
				   customer: str | None = None, resource: str | None = None,
				   exclude_name: str | None = None,
				   statuses: tuple = ACTIVE_STATUSES,
				   match: dict | None = None) -> list[dict]:
	"""Find overlapping schedule rows in any activity schedule doctype.

	Requires the schedule doctype to expose ``slot_start``/``slot_end``
	Datetime fields (computed on validate) plus optional ``customer`` and
	``resource`` fields. ``match`` accepts ``{fieldname: value}`` pairs for
	any other field the doctype exposes (e.g. ``student``, ``patient``,
	``teacher``) — each is applied only when the field exists.
	"""
	status_ph = ", ".join(["%(st_{0})s".format(i) for i in range(len(statuses))])
	conditions = [
		"slot_start < %(end)s",
		"slot_end > %(start)s",
		f"status IN ({status_ph})",
	]
	params = {
		"start": get_datetime(slot_start),
		"end": get_datetime(slot_end),
	}
	for i, st in enumerate(statuses):
		params[f"st_{i}"] = st
	if customer is not None and frappe.get_meta(schedule_doctype).has_field("customer"):
		conditions.append("customer = %(customer)s")
		params["customer"] = customer
	if resource is not None and frappe.get_meta(schedule_doctype).has_field("resource"):
		conditions.append("resource = %(resource)s")
		params["resource"] = resource
	meta = frappe.get_meta(schedule_doctype)
	for i, (field, value) in enumerate((match or {}).items()):
		if value is not None and meta.has_field(field):
			key = f"match_{i}"
			conditions.append(f"`{field}` = %({key})s")
			params[key] = value
	if exclude_name:
		conditions.append("name != %(exclude)s")
		params["exclude"] = exclude_name

	return frappe.db.sql(
		f"""
		SELECT name, slot_start, slot_end, status
		FROM `tab{schedule_doctype}`
		WHERE {" AND ".join(conditions)}
		""",
		params,
		as_dict=True,
	)


def check_availability(schedule_doctype: str, slot_start, slot_end,
					   **kwargs) -> tuple[bool, list[dict]]:
	"""Return (available, conflicts)."""
	conflicts = find_conflicts(schedule_doctype, slot_start, slot_end, **kwargs)
	return (not conflicts, conflicts)
