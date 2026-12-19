# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt
"""Normalized document-state snapshots for change detection.

Sync/migrate code rebuilds child rows from scratch on every run (new ``name``
hashes, ``__islocal`` flags), so raw ``as_dict()`` never compares equal across
runs. Comparing field values only — order via list position — keeps the check
honest: identical business content means the DB write (and any JSON re-export
in ``on_update``) can be skipped safely.
"""

from __future__ import annotations

_COMPARE_DROP_KEYS = {"creation", "modified", "modified_by", "owner", "idx"}


def comparable_doc_state(doc) -> dict:
	data = doc.as_dict()
	for key in list(data):
		if key.startswith("__"):
			data.pop(key, None)
	# ``content`` is a JSON string; escaping differences must not count as
	# changes. Compare the parsed structure instead.
	_content = data.get("content")
	if isinstance(_content, str) and _content.strip().startswith(("[", "{")):
		try:
			import json as _json

			data["content"] = _json.loads(_content)
		except Exception:
			pass
	for df in doc.meta.get_table_fields():
		rows = data.get(df.fieldname)
		if not isinstance(rows, list):
			continue
		for row in rows:
			if isinstance(row, dict):
				row.pop("name", None)
				for k in list(row):
					if k.startswith("__") or k in _COMPARE_DROP_KEYS:
						row.pop(k, None)
	return data
