import frappe


def execute():
	"""Add indexes on `activity` columns — the desk activity filter and org-scope
	PQC append `activity IN (...)` to list queries on every scoped DocType."""
	created = []
	rows = frappe.db.sql(
		"""
		SELECT TABLE_NAME FROM information_schema.COLUMNS
		WHERE TABLE_SCHEMA = DATABASE() AND COLUMN_NAME = 'activity'
		  AND TABLE_NAME LIKE 'tab%'
		""",
		as_dict=True,
	)
	for r in rows:
		table = r.TABLE_NAME
		idx = f"idx_{table[3:].lower().replace(' ','_')}_activity"[:60]
		exists = frappe.db.sql(
			"""SELECT 1 FROM information_schema.STATISTICS
			   WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s AND INDEX_NAME=%s LIMIT 1""",
			(table, idx),
		)
		if exists:
			continue
		try:
			frappe.db.sql(f"ALTER TABLE `{table}` ADD INDEX `{idx}` (`activity`)")
			created.append(table)
		except Exception as e:
			frappe.log_error(title=f"activity index failed: {table}", message=str(e))
	frappe.db.commit()
	frappe.logger().info(f"activity indexes created on {len(created)} tables")
