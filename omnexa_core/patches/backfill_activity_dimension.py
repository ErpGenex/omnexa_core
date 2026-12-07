import frappe


def execute():
	"""Backfill the ``activity`` dimension on rows created before the column existed.

	Derivation order per DocType (only where the column exists and rows are
	untagged):

	1. ``project`` / ``project_contract`` link → owning Project's activity.
	2. Branch → if the branch is bound to exactly ONE activity, use it.
	3. Company → if the company runs exactly ONE activity, use it.

	Ambiguous rows stay NULL — they remain visible only in the unfiltered
	("all activities") view until tagged manually or via the save-time
	``_apply_activity_default`` hook.
	"""
	# activity name → set of branch names bound to it
	branch_activities: dict[str, set] = {}
	for r in frappe.get_all(
		"Branch Activity",
		filters={"activity": ["is", "set"]},
		fields=["branch", "activity"],
	):
		branch_activities.setdefault(r.branch, set()).add(r.activity)

	company_activities: dict[str, set] = {}
	for branch, acts in branch_activities.items():
		comp = frappe.db.get_value("Branch", branch, "company")
		if comp:
			company_activities.setdefault(comp, set()).update(acts)

	# DocTypes that gained ``activity`` in the universal rollout.
	doctypes = _scoped_doctypes()

	total = 0
	for doctype in doctypes:
		meta = frappe.get_meta(doctype)
		if not meta.has_field("activity"):
			continue
		fields = ["name"]
		for f in ("project", "project_contract", "branch", "company"):
			if meta.has_field(f):
				fields.append(f)
		project_field = "project" if meta.has_field("project") else (
			"project_contract" if meta.has_field("project_contract") else None)
		branch_field = "branch" if meta.has_field("branch") else None
		company_field = "company" if meta.has_field("company") else None

		rows = frappe.get_all(
			doctype,
			filters={"activity": ["is", "not set"]},
			fields=fields,
			limit_page_length=0,
		)
		if not rows:
			continue
		updates = []
		for r in rows:
			act = None
			if project_field and r.get(project_field):
				link_dt = "Project" if project_field == "project" else "Project Contract"
				try:
					if frappe.get_meta(link_dt).has_field("activity"):
						act = frappe.db.get_value(link_dt, r.get(project_field), "activity")
				except Exception:
					act = None
			if not act and branch_field and r.get(branch_field):
				acts = branch_activities.get(r.get(branch_field))
				if acts and len(acts) == 1:
					act = next(iter(acts))
			if not act and company_field and r.get(company_field):
				acts = company_activities.get(r.get(company_field))
				if acts and len(acts) == 1:
					act = next(iter(acts))
			if act:
				updates.append((act, r.name))
		for act, name in updates:
			frappe.db.set_value(doctype, name, "activity", act, update_modified=False)
		total += len(updates)
	frappe.db.commit()
	frappe.logger().info(f"activity backfill: tagged {total} rows")


def _scoped_doctypes() -> list[str]:
	"""All non-single, non-child DocTypes carrying an ``activity`` field."""
	out = []
	for name in frappe.get_all(
		"DocType",
		filters={"istable": 0, "issingle": 0},
		pluck="name",
	):
		try:
			if frappe.get_meta(name).has_field("activity"):
				out.append(name)
		except Exception:
			continue
	return out
