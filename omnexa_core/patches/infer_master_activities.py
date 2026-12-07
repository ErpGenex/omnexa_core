import frappe

#: master DocType → (transaction DocType, link field on the transaction)
MASTER_TX_SOURCES = {
	"Customer": ("Sales Invoice", "customer"),
	"Supplier": ("Purchase Invoice", "supplier"),
}


def execute():
	"""Infer ``activity`` for counterparty masters from their transactions.

	For each master the dominant activity across its transactional documents
	(most frequent non-empty value) becomes the master's primary activity.
	Masters without tagged transactions keep NULL — they stay visible only in
	the unfiltered view until tagged manually.
	"""
	updated = {}
	for master_dt, (tx_dt, link_fld) in MASTER_TX_SOURCES.items():
		if not frappe.db.exists("DocType", tx_dt):
			continue
		meta = frappe.get_meta(tx_dt)
		if not (meta.has_field("activity") and meta.has_field(link_fld)):
			continue
		master_meta = frappe.get_meta(master_dt)
		if not master_meta.has_field("activity"):
			continue
		rows = frappe.db.sql(
			f"""
			SELECT `{link_fld}` AS master, `activity`, COUNT(*) AS c
			FROM `tab{tx_dt}`
			WHERE `activity` IS NOT NULL AND `activity` != ''
			GROUP BY `{link_fld}`, `activity`
			""",
			as_dict=True,
		)
		best: dict[str, tuple[int, str]] = {}
		for r in rows:
			cur = best.get(r.master)
			if cur is None or r.c > cur[0]:
				best[r.master] = (r.c, r.activity)
		count = 0
		for master, (_c, act) in best.items():
			if not frappe.db.get_value(master_dt, master, "activity"):
				frappe.db.set_value(master_dt, master, "activity", act, update_modified=False)
				count += 1
		updated[master_dt] = count

	# Fallback: masters still untagged inherit their branch's dominant activity
	# (the activity carrying the most tagged transactions on that branch).
	fallback = {}
	for master_dt, (tx_dt, _lf) in MASTER_TX_SOURCES.items():
		if not frappe.db.exists("DocType", tx_dt):
			continue
		tx_meta = frappe.get_meta(tx_dt)
		if not (tx_meta.has_field("activity") and tx_meta.has_field("branch")):
			continue
		master_meta = frappe.get_meta(master_dt)
		if not (master_meta.has_field("activity") and master_meta.has_field("branch")):
			continue
		counts: dict[str, dict[str, int]] = {}
		comp_counts: dict[str, dict[str, int]] = {}
		for r in frappe.db.sql(
			f"""
			SELECT branch, company, activity, COUNT(*) AS c
			FROM `tab{tx_dt}`
			WHERE activity IS NOT NULL AND activity != ''
			GROUP BY branch, company, activity
			""",
			as_dict=True,
		):
			if r.branch:
				counts.setdefault(r.branch, {})[r.activity] = r.c
			if r.company:
				comp_counts.setdefault(r.company, {})[r.activity] = \
					comp_counts.setdefault(r.company, {}).get(r.activity, 0) + r.c
		dominant = {
			b: max(acts.items(), key=lambda kv: kv[1])[0] for b, acts in counts.items()
		}
		comp_dominant = {
			c: max(acts.items(), key=lambda kv: kv[1])[0] for c, acts in comp_counts.items()
		}
		count = 0
		for r in frappe.get_all(
			master_dt,
			filters={"activity": ["is", "not set"]},
			fields=["name", "branch", "company"],
		):
			act = dominant.get(r.branch) or comp_dominant.get(r.company)
			if act:
				frappe.db.set_value(master_dt, r.name, "activity", act, update_modified=False)
				count += 1
		fallback[master_dt] = count
	updated["_branch_dominant_fallback"] = fallback

	# Employees (and any other untagged company/branch-scoped masters) inherit
	# the dominant activity of their branch, then their company.
	generic = {}
	for dt in ("Employee", "Company Partner", "Legal Client"):
		if not frappe.db.exists("DocType", dt):
			continue
		meta = frappe.get_meta(dt)
		if not meta.has_field("activity"):
			continue
		has_branch = meta.has_field("branch")
		has_company = meta.has_field("company")
		if not (has_branch or has_company):
			continue
		# dominant per branch/company across ALL tagged transactional tables
		stats: dict[str, dict[str, int]] = {}
		for tx_dt in ("Sales Invoice", "Purchase Invoice"):
			if not frappe.db.exists("DocType", tx_dt):
				continue
			tx_meta = frappe.get_meta(tx_dt)
			if not (tx_meta.has_field("activity") and tx_meta.has_field("company")):
				continue
			for r in frappe.db.sql(
				f"""
				SELECT company, activity, COUNT(*) AS c
				FROM `tab{tx_dt}`
				WHERE activity IS NOT NULL AND activity != ''
				GROUP BY company, activity
				""",
				as_dict=True,
			):
				if r.company:
					stats.setdefault(r.company, {})[r.activity] = \
						stats.setdefault(r.company, {}).get(r.activity, 0) + r.c
		comp_dom = {
			c: max(acts.items(), key=lambda kv: kv[1])[0] for c, acts in stats.items()
		}
		fields = ["name"] + ([f for f in ("branch", "company") if meta.has_field(f)])
		count = 0
		for r in frappe.get_all(
			dt,
			filters={"activity": ["is", "not set"]},
			fields=fields,
		):
			act = comp_dom.get(r.get("company"))
			if act:
				frappe.db.set_value(dt, r.name, "activity", act, update_modified=False)
				count += 1
		generic[dt] = count
	updated["_generic_company_dominant"] = generic

	# Customer Profile inherits its linked Customer's activity.
	prof_meta = frappe.get_meta("Customer Profile")
	if prof_meta.has_field("activity") and prof_meta.has_field("linked_customer"):
		count = 0
		for r in frappe.get_all(
			"Customer Profile",
			filters={"activity": ["is", "not set"], "linked_customer": ["is", "set"]},
			fields=["name", "linked_customer"],
		):
			act = frappe.db.get_value("Customer", r.linked_customer, "activity")
			if act:
				frappe.db.set_value("Customer Profile", r.name, "activity", act, update_modified=False)
				count += 1
		updated["Customer Profile"] = count

	frappe.db.commit()
	frappe.logger().info(f"infer_master_activities: {updated}")
