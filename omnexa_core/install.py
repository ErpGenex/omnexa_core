# Copyright (c) 2026, Omnexa and contributors
# License: MIT. See license.txt

import os
import shutil
import subprocess
import sys
import importlib
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen
from pathlib import Path
from json import dumps
from json import loads

from contextlib import contextmanager
from typing import Any, Iterable

import frappe
from frappe import _
from frappe.installer import install_app as install_site_app
from frappe.installer import update_site_config
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields


def _drop_standard_field_collisions(custom_fields):
	"""Drop custom-field definitions whose fieldname already exists as a
	STANDARD (non-Custom-Field) field on the target DocType — inserting them
	fails validation with 'field already exists'. Existing Custom Fields are
	kept so update=True can still refresh them."""
	out = {}
	for doctype, fields in (custom_fields or {}).items():
		if isinstance(fields, dict):
			fields = [fields]
		meta = frappe.get_meta(doctype)
		kept = []
		for df in fields:
			fn = df.get("fieldname")
			if (
				fn
				and meta.get_field(fn)
				and not frappe.db.exists("Custom Field", {"dt": doctype, "fieldname": fn})
			):
				continue
			kept.append(df)
		if kept:
			out[doctype] = kept
	return out


def _create_custom_fields(custom_fields, update=True, **kwargs):
	return create_custom_fields(_drop_standard_field_collisions(custom_fields), update=update, **kwargs)
from frappe.utils import cint, flt
from frappe.utils import get_bench_path
from frappe.utils.file_manager import save_file


from omnexa_core.omnexa_core.install_pkg.constants import (
	OPTIONAL_OMNEXA_ENG_STUB_APPS,
	REQUIRED_SITE_APPS,
	SUPPORTED_FRAPPE_MAJOR,
	strict_required_site_apps as _strict_required_site_apps,
)


@contextmanager
def _tolerate_missing_eng_stub_required_apps():
	"""Strip optional ``omnexa_eng_*`` from engineering consulting hooks during ``install_app``."""
	orig = frappe.get_hooks

	def _wrapped(hook=None, default="_KEEP_DEFAULT_LIST", app_name=None):
		if hook is not None:
			return orig(hook=hook, default=default, app_name=app_name)
		h = orig(hook=None, default=default, app_name=app_name)
		if app_name == "omnexa_engineering_consulting":
			ra = h.get("required_apps") or []
			filtered = [
				a
				for a in ra
				if not (isinstance(a, str) and a.strip() in OPTIONAL_OMNEXA_ENG_STUB_APPS)
			]
			if len(filtered) != len(ra):
				h = frappe._dict(dict(h))
				h["required_apps"] = filtered
		return h

	frappe.get_hooks = _wrapped
	try:
		yield
	finally:
		frappe.get_hooks = orig


# Auto `bench get-app` for REQUIRED_SITE_APPS when sources are missing (set OMNEXA_AUTO_GET_APPS=0 to disable).
DEFAULT_APPS_GIT_ORG = os.environ.get("ERPGENEX_GITHUB_ORG", "ErpGenex")
DEFAULT_APPS_GIT_BRANCH = os.environ.get("OMNEXA_APPS_BRANCH", "develop")
GITHUB_API_BASE = "https://api.github.com"
CORE_APP_SLUG = "omnexa_core"
_DISCOVERED_ORG_APP_DEFAULT_BRANCH: dict[str, str] = {}


def _truthy_env(name: str, default: str = "0") -> bool:
	return str(os.environ.get(name, default)).strip().lower() in ("1", "true", "yes", "on")


def _github_app_clone_urls(org: str, app: str) -> list[str]:
	"""URLs to try with ``bench get-app`` (private org repos often need SSH when HTTPS has no token).

	- ``OMNEXA_APPS_GIT_USE_SSH=1``: SSH only (``git@github.com:org/app.git``).
	- Otherwise HTTPS first, then SSH unless ``OMNEXA_APPS_GIT_HTTPS_FALLBACK_SSH=0``.
	- ``OMNEXA_GITHUB_SSH_HOST`` defaults to ``github.com`` (GitHub Enterprise: e.g. ``github.company.com``).
	"""
	org = (org or "").strip()
	app = (app or "").strip()
	if not org or not app:
		return []

	host = (os.environ.get("OMNEXA_GITHUB_SSH_HOST") or "github.com").strip()
	ssh_url = f"git@{host}:{org}/{app}.git"
	https_url = f"https://github.com/{org}/{app}.git"

	if _truthy_env("OMNEXA_APPS_GIT_USE_SSH"):
		return [ssh_url]

	out = [https_url]
	if _truthy_env("OMNEXA_APPS_GIT_HTTPS_FALLBACK_SSH", "1"):
		out.append(ssh_url)
	return out


def _auto_get_apps_enabled() -> bool:
	return str(os.environ.get("OMNEXA_AUTO_GET_APPS", "1")).strip().lower() not in (
		"0",
		"false",
		"no",
		"off",
	)


def _conf_flag(name: str) -> bool | None:
	try:
		value = frappe.conf.get(name)
	except Exception:
		return None
	if value is None:
		return None
	return str(value).strip().lower() in ("1", "true", "yes", "on")


def _auto_discover_github_apps_enabled() -> bool:
	conf = _conf_flag("omnexa_install_all_github_apps")
	if conf is not None:
		return conf
	return str(os.environ.get("OMNEXA_INSTALL_ALL_GITHUB_APPS", "0")).strip().lower() in (
		"1",
		"true",
		"yes",
		"on",
	)


def _auto_install_site_apps_enabled() -> bool:
	"""Whether omnexa_core should auto-install fetched apps on the site.

	Default is enabled. Advanced users can disable with ``OMNEXA_AUTO_INSTALL_SITE_APPS=0``.
	"""
	return str(os.environ.get("OMNEXA_AUTO_INSTALL_SITE_APPS", "1")).strip().lower() in (
		"1",
		"true",
		"yes",
		"on",
	)


def _auto_install_full_stack_on_core_enabled() -> bool:
	"""Install only the core/basic stack by default — not ``sites/apps.txt`` / org discovery.

	Set ``OMNEXA_AUTO_INSTALL_FULL_STACK_ON_CORE=1`` or site config
	``omnexa_auto_install_full_stack_on_core: 1`` for legacy full-bench bootstrap.
	"""
	conf = _conf_flag("omnexa_auto_install_full_stack_on_core")
	if conf is not None:
		return conf
	return str(os.environ.get("OMNEXA_AUTO_INSTALL_FULL_STACK_ON_CORE", "0")).strip().lower() in (
		"1",
		"true",
		"yes",
		"on",
	)


def _auto_final_migrate_after_stack_bootstrap_enabled() -> bool:
	"""After batch-installing stack apps, run one full ``SiteMigration`` before desk rebuild.

	KPIs / Number Cards / Chart rows must exist before ``sync_all_workspace_kpi_layout`` to avoid
	empty blocks on Desk. Disable with ``OMNEXA_AUTO_FINAL_MIGRATE_AFTER_STACK_BOOTSTRAP=0``."""
	return str(os.environ.get("OMNEXA_AUTO_FINAL_MIGRATE_AFTER_STACK_BOOTSTRAP", "1")).strip().lower() not in (
		"0",
		"false",
		"no",
		"off",
	)


def _auto_bench_build_after_core_bootstrap_enabled() -> bool:
	"""Run ``bench build`` after ``omnexa_core`` bootstrap (``bench get-app`` often uses ``--skip-assets``).

	Without a build, icons and bundled desk assets can be missing compared to a dev machine.
	Disable with ``OMNEXA_AUTO_BENCH_BUILD_AFTER_CORE_BOOTSTRAP=0`` (CI / large benches)."""
	return str(os.environ.get("OMNEXA_AUTO_BENCH_BUILD_AFTER_CORE_BOOTSTRAP", "1")).strip().lower() not in (
		"0",
		"false",
		"no",
		"off",
	)


def _reinit_frappe_site_after_site_migration(site: str) -> None:
	"""``SiteMigration.run`` ends with ``frappe.destroy()``; reconnect before further ``frappe.db`` use."""
	site = (site or "").strip()
	if not site:
		return
	frappe.init(site=site)
	frappe.connect()


def _maybe_run_full_site_migration_for_stack(*, skip_search_index: int = 1) -> None:
	from frappe.migrate import SiteMigration

	site = frappe.local.site
	frappe.db.commit()
	frappe.clear_cache()
	SiteMigration(skip_search_index=bool(cint(skip_search_index))).run(site=site)
	_reinit_frappe_site_after_site_migration(site)


def _maybe_run_bench_build_best_effort() -> None:
	"""Never throw: install-app must succeed even if asset build fails."""
	bench_cmd = shutil.which("bench")
	if not bench_cmd:
		frappe.log_error("bench not in PATH; skipped bench build", "Omnexa: bench build skipped")
		return
	bench_path = get_bench_path()
	env = os.environ.copy()
	env.setdefault("GIT_TERMINAL_PROMPT", "0")
	try:
		proc = subprocess.run(
			[bench_cmd, "build"],
			cwd=bench_path,
			capture_output=True,
			text=True,
			env=env,
			timeout=7200,
			check=False,
		)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: bench build exception (non-fatal)")
		return
	if proc.returncode != 0:
		msg = (proc.stderr or proc.stdout or "").strip() or f"exit code {proc.returncode}"
		frappe.log_error(title="Omnexa: bench build failed (non-fatal)", message=msg[:8000])


def _is_installable_omnexa_repo(repo_name: str) -> bool:
	name = (repo_name or "").strip()
	if not name or name == CORE_APP_SLUG:
		return False
	if name in {"frappe", "erpnext", "payments"}:
		return False
	return name.startswith("omnexa_") or name.startswith("erpgenex_")


def _discover_org_apps_from_github() -> list[str]:
	"""List installable app repositories from the configured GitHub organization."""
	global _DISCOVERED_ORG_APP_DEFAULT_BRANCH
	org = (os.environ.get("ERPGENEX_GITHUB_ORG") or DEFAULT_APPS_GIT_ORG).strip()
	token = (os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or "").strip()
	page = 1
	per_page = 100
	found: list[str] = []
	_DISCOVERED_ORG_APP_DEFAULT_BRANCH = {}

	while True:
		url = f"{GITHUB_API_BASE}/orgs/{quote(org)}/repos?type=all&per_page={per_page}&page={page}"
		req = Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "omnexa-core-installer"
	})
		if token:
			req.add_header("Authorization", f"Bearer {token}")
		try:
			with urlopen(req, timeout=30) as resp:
				payload = loads(resp.read().decode("utf-8"))
		except (HTTPError, URLError, TimeoutError):
			frappe.log_error(frappe.get_traceback(), "Omnexa: GitHub app discovery failed")
			return []
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Omnexa: GitHub app discovery failed")
			return []

		if not isinstance(payload, list) or not payload:
			break

		for repo in payload:
			name = str((repo or {}).get("name") or "").strip()
			is_archived = bool((repo or {}).get("archived"))
			default_branch = str((repo or {}).get("default_branch") or "").strip()
			repo_size = int((repo or {}).get("size") or 0)
			if _is_installable_omnexa_repo(name):
				if is_archived:
					continue
				# Empty repositories (size=0 / no default branch) cannot be installed via bench get-app.
				if repo_size <= 0 or not default_branch:
					continue
				found.append(name)
				_DISCOVERED_ORG_APP_DEFAULT_BRANCH[name] = default_branch

		if len(payload) < per_page:
			break
		page += 1

	return sorted(set(found))


def _branch_candidates_for_app(app: str) -> list[str]:
	"""Build branch fallback order for cloning an app."""
	candidates: list[str] = []
	seen = set()
	for item in (
		(os.environ.get("OMNEXA_APPS_BRANCH") or "").strip(),
		(_DISCOVERED_ORG_APP_DEFAULT_BRANCH.get(app) or "").strip(),
		DEFAULT_APPS_GIT_BRANCH.strip(),
		"develop",
		"main",
		"master",
	):
		if not item or item in seen:
			continue
		seen.add(item)
		candidates.append(item)
	return candidates


def _apps_from_apps_txt() -> list[str]:
	"""Apps listed in ``sites/apps.txt`` (bench manifest), in file order.

	``install_required_site_apps`` / ``sync_stack`` use :func:`_target_site_apps` so the whole stack
	in ``apps.txt`` is installed with omnexa_core — not only :data:`REQUIRED_SITE_APPS`.
	Framework apps and ``omnexa_core`` are skipped (core is already the install entrypoint).
	"""
	bench_path = Path(get_bench_path())
	apps_txt = bench_path / "sites" / "apps.txt"
	if not apps_txt.is_file():
		return []

	skip = frozenset({"frappe", "erpnext", "payments", "omnexa_core"})
	out: list[str] = []
	seen: set[str] = set()
	for raw in apps_txt.read_text(encoding="utf-8").splitlines():
		app = (raw or "").strip()
		if not app or app in skip or app in seen:
			continue
		seen.add(app)
		out.append(app)
	return out


def _target_site_apps() -> list[str]:
	"""Apps that should be fetched/installed with omnexa_core bootstrap.

	Order: mandatory :data:`REQUIRED_SITE_APPS`, then anything extra in ``sites/apps.txt``, then
	optional GitHub org discovery (when enabled).
	"""
	seen: set[str] = set()
	out: list[str] = []

	for app in REQUIRED_SITE_APPS:
		if app not in seen:
			seen.add(app)
			out.append(app)

	for app in _apps_from_apps_txt():
		if app not in seen:
			seen.add(app)
			out.append(app)

	if _auto_discover_github_apps_enabled():
		for app in _discover_org_apps_from_github():
			if app not in seen:
				seen.add(app)
				out.append(app)

	return out


def _required_app_hooks_path(app: str) -> Path:
	return Path(get_bench_path()) / "apps" / app / app / "hooks.py"


def _app_source_present(app: str) -> bool:
	return _required_app_hooks_path(app).is_file()


def _ensure_app_import_path(app: str) -> None:
	"""Make a fetched app importable in the current Python process."""
	app_root = str(Path(get_bench_path()) / "apps" / app)
	if app_root not in sys.path:
		sys.path.insert(0, app_root)


def _ensure_required_apps_importable() -> None:
	for app in _target_site_apps():
		if _app_source_present(app):
			_ensure_app_import_path(app)
	importlib.invalidate_caches()


def _repair_apps_txt_entries(lines: list[str]) -> list[str]:
	"""Repair malformed apps.txt entries where two app names were concatenated."""
	known = ["frappe", "erpnext", "payments", *REQUIRED_SITE_APPS]
	known_set = set(known)
	out = []
	changed = False

	for raw in lines:
		line = (raw or "").strip()
		if not line:
			continue
		if line in known_set:
			out.append(line)
			continue

		# Try splitting concatenated app names (e.g. omnexa_coreerpgenex_theme_0426).
		split_done = False
		for left in known:
			if not line.startswith(left):
				continue
			right = line[len(left) :]
			if right in known_set:
				out.extend([left, right])
				changed = True
				split_done = True
				break
		if split_done:
			continue

		out.append(line)

	# Preserve order while removing duplicates.
	deduped = []
	seen = set()
	for app in out:
		if app in seen:
			if app in known_set:
				changed = True
			continue
		seen.add(app)
		deduped.append(app)

	return deduped if changed else [ln.strip() for ln in lines if (ln or "").strip()]


def _run_bench_cli(args: list[str]) -> subprocess.CompletedProcess[str]:
	bench_cmd = shutil.which("bench")
	if not bench_cmd:
		frappe.throw(
			"The `bench` CLI is not in PATH; cannot clone ErpGenEx apps automatically. "
			"Add bench to PATH or run `bench get-app` for missing apps, then install omnexa_core again."
		)
	bench_path = get_bench_path()
	env = os.environ.copy()
	# Never block waiting for interactive git credentials during automated app discovery.
	env["GIT_TERMINAL_PROMPT"] = "0"
	return subprocess.run(
		[bench_cmd, *args],
		cwd=bench_path,
		capture_output=True,
		text=True,
		env=env,
		timeout=3600,
		check=False,
	)


def _bench_cli_or_throw(args: list[str], intro: str) -> None:
	proc = _run_bench_cli(args)
	if proc.returncode != 0:
		err = (proc.stderr or proc.stdout or "").strip() or f"exit code {proc.returncode}"
		frappe.throw(f"{intro}\n{err}")


def ensure_required_apps_fetched():
	"""Clone missing ErpGenEx apps into the bench via `bench get-app` (skip-assets build race).

	Uses :func:`_target_site_apps` (mandatory set + ``sites/apps.txt`` + optional GitHub org discovery).
	Failures for apps outside :data:`REQUIRED_SITE_APPS` are logged; missing mandatory apps raise.

	Called from before_install / before_migrate / :func:`install_required_site_apps` / :func:`sync_stack`.
	"""
	if not _auto_get_apps_enabled():
		return

	target_apps = _target_site_apps()
	missing = [app for app in target_apps if not _app_source_present(app)]
	if not missing:
		return

	org = (os.environ.get("ERPGENEX_GITHUB_ORG") or DEFAULT_APPS_GIT_ORG).strip()
	required_set = set(_strict_required_site_apps())
	required_failures = []

	for app in missing:
		fetched = False
		errs: list[str] = []

		for url in _github_app_clone_urls(org, app):
			last_err = ""
			for branch in _branch_candidates_for_app(app):
				proc = _run_bench_cli(["get-app", url, "--branch", branch, "--skip-assets"])
				if proc.returncode == 0:
					fetched = True
					break
				last_err = (proc.stderr or proc.stdout or "").strip() or f"exit code {proc.returncode}"

			if not fetched:
				proc = _run_bench_cli(["get-app", url, "--skip-assets"])
				if proc.returncode == 0:
					fetched = True
				else:
					last_err = (proc.stderr or proc.stdout or "").strip() or f"exit code {proc.returncode}"

			if fetched:
				break
			errs.append(f"{url}\n{last_err}")

		if fetched:
			continue

		combined = "\n\n---\n\n".join(errs) if errs else "unknown error"
		urls_tried = " | ".join(_github_app_clone_urls(org, app))

		if app in required_set:
			required_failures.append((app, urls_tried, combined))
		else:
			frappe.log_error(
				title="Omnexa: optional org app fetch skipped",
				message=f"App: {app}\nTried: {urls_tried}\nError:\n{combined}",
			)

	if required_failures:
		first = required_failures[0]
		hint = (
			"\n\nFor private GitHub repos: add a deploy key or use "
			"`OMNEXA_APPS_GIT_USE_SSH=1` with `git@github.com` access, or configure HTTPS credentials "
			"(e.g. `git config credential.helper` / `GH_TOKEN`)."
		)
		frappe.throw(
			f"Failed to fetch required app `{first[0]}`. Tried: {first[1]}.\n{first[2]}{hint}"
		)

	_bench_cli_or_throw(
		["setup", "requirements"],
		"Fetched required apps but `bench setup requirements` failed.",
	)
	_ensure_required_apps_importable()


def before_install():
	enforce_supported_frappe_version()
	ensure_required_apps_fetched()
	ensure_required_apps_are_registered()


def before_migrate():
	enforce_supported_frappe_version()
	ensure_required_apps_fetched()
	ensure_required_apps_are_registered()


def enforce_supported_frappe_version():
	"""Fail early when running on an unsupported Frappe major release."""
	version_text = (getattr(frappe, "__version__", "") or "").strip()
	if not version_text:
		return

	major_token = version_text.split(".", 1)[0]
	try:
		major = int(major_token)
	except ValueError:
		return

	if major != SUPPORTED_FRAPPE_MAJOR:
		frappe.throw(
			f"Unsupported Frappe version '{version_text}' for omnexa_core. "
			f"Supported range is >=15.0,<16.0.",
			frappe.ValidationError,
		)


def sync_vertical_app_workspace_menus() -> dict:
	"""Rebuild app-owned workspace sidebars (Construction, Healthcare, Education full catalogs)."""
	stats: dict = {}
	installed = set(frappe.get_installed_apps() or [])
	if "omnexa_construction" in installed:
		try:
			from omnexa_construction.workspace.construction_workspace import sync_construction_workspace_menu

			stats["construction"] = sync_construction_workspace_menu(save=True)
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Omnexa: sync Construction workspace menu")
	if "omnexa_healthcare" in installed:
		try:
			from omnexa_healthcare.workspace.healthcare_workspace import sync_healthcare_workspace_menu

			stats["healthcare"] = sync_healthcare_workspace_menu(save=True, rebuild=True)
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Omnexa: sync Healthcare workspace menu")
	if "omnexa_education" in installed:
		try:
			from omnexa_education.workspace.education_workspace import sync_education_workspace_menu

			stats["education"] = sync_education_workspace_menu(save=True, rebuild=True)
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Omnexa: sync Education workspace menu")
	if "omnexa_car_rental" in installed:
		try:
			from omnexa_car_rental.workspace.car_rental_workspace import sync_car_rental_workspace_menu

			stats["car_rental"] = sync_car_rental_workspace_menu(save=True, rebuild=True)
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Omnexa: sync Car Rental workspace menu")
	if "omnexa_projects_pm" in installed:
		try:
			from omnexa_projects_pm.workspace.projects_workspace import sync_projects_workspace_menu

			stats["projects_pm"] = sync_projects_workspace_menu(save=True, rebuild=True)
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Omnexa: sync Projects PM workspace menu")
	if "omnexa_trading" in installed:
		try:
			from omnexa_trading.workspace.trading_workspace import sync_trading_workspace_menu

			stats["trading"] = sync_trading_workspace_menu(save=True, rebuild=True)
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Omnexa: sync Trading workspace menu")
	if "omnexa_manufacturing" in installed:
		try:
			from omnexa_manufacturing.workspace.manufacturing_workspace import sync_manufacturing_workspace_menu

			stats["manufacturing"] = sync_manufacturing_workspace_menu(save=True, rebuild=True)
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Omnexa: sync Manufacturing workspace menu")
	if "omnexa_tourism" in installed:
		try:
			from omnexa_tourism.workspace.tour_workspace import sync_tour_workspace_menu

			stats["tourism"] = sync_tour_workspace_menu(save=True, rebuild=True)
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Omnexa: sync Tourism workspace menu")
	if "omnexa_engineering_consulting" in installed:
		try:
			from omnexa_engineering_consulting.workspace.eng_workspace import sync_eng_workspace_menu

			stats["engineering_consulting"] = sync_eng_workspace_menu(save=True, rebuild=True)
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Omnexa: sync Engineering workspace menu")
	if "omnexa_restaurant" in installed:
		try:
			from omnexa_restaurant.workspace.rest_workspace import sync_rest_workspace_menu

			stats["restaurant"] = sync_rest_workspace_menu(save=True, rebuild=True)
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Omnexa: sync Restaurant workspace menu")
	if "omnexa_services" in installed:
		try:
			from omnexa_services.workspace.svc_workspace import sync_svc_workspace_menu

			stats["services"] = sync_svc_workspace_menu(save=True, rebuild=True)
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Omnexa: sync Services workspace menu")
	if "omnexa_agriculture" in installed:
		try:
			from omnexa_agriculture.workspace.agri_workspace import sync_agri_workspace_menu

			stats["agriculture"] = sync_agri_workspace_menu(save=True, rebuild=True)
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Omnexa: sync Agriculture workspace menu")
	if "omnexa_hr" in installed:
		try:
			from omnexa_hr.workspace.hr_workspace import sync_hr_workspace_menu

			stats["hr"] = sync_hr_workspace_menu(save=True, rebuild=True)
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Omnexa: sync HR workspace menu")
	if "omnexa_accounting" in installed:
		try:
			from omnexa_accounting.workspace.acct_workspace import sync_acct_workspace_menu

			stats["accounting"] = sync_acct_workspace_menu(save=True, rebuild=True)
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Omnexa: sync Accounting workspace menu")
	if "omnexa_nursery" in installed:
		try:
			from omnexa_nursery.workspace.nurs_workspace import sync_nurs_workspace_menu

			stats["nursery"] = sync_nurs_workspace_menu(save=True, rebuild=True)
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Omnexa: sync Nursery workspace menu")
	if "omnexa_fixed_assets" in installed:
		try:
			from omnexa_fixed_assets.workspace.fa_workspace import sync_fa_workspace_menu

			stats["fixed_assets"] = sync_fa_workspace_menu(save=True, rebuild=True)
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Omnexa: sync Fixed Assets workspace menu")
	_finance_sync = (
		("omnexa_finance_engine", "omnexa_finance_engine.workspace.fe_workspace", "sync_fe_workspace_menu", "finance_engine"),
		("omnexa_credit_engine", "omnexa_credit_engine.workspace.ce_workspace", "sync_ce_workspace_menu", "credit_engine"),
		("omnexa_credit_risk", "omnexa_credit_risk.workspace.rk_workspace", "sync_rk_workspace_menu", "credit_risk"),
		("omnexa_alm", "omnexa_alm.workspace.al_workspace", "sync_al_workspace_menu", "alm"),
		("omnexa_consumer_finance", "omnexa_consumer_finance.workspace.cf_workspace", "sync_cf_workspace_menu", "consumer_finance"),
		("omnexa_vehicle_finance", "omnexa_vehicle_finance.workspace.vf_workspace", "sync_vf_workspace_menu", "vehicle_finance"),
		("omnexa_mortgage_finance", "omnexa_mortgage_finance.workspace.mg_workspace", "sync_mg_workspace_menu", "mortgage_finance"),
		("omnexa_factoring", "omnexa_factoring.workspace.fc_workspace", "sync_fc_workspace_menu", "factoring"),
		("omnexa_sme_retail_finance", "omnexa_sme_retail_finance.workspace.sr_workspace", "sync_sr_workspace_menu", "sme_retail_finance"),
		("omnexa_leasing_finance", "omnexa_leasing_finance.workspace.lf_workspace", "sync_lf_workspace_menu", "leasing_finance"),
		("omnexa_statutory_audit", "omnexa_statutory_audit.workspace.sa_workspace", "sync_sa_workspace_menu", "statutory_audit"),
	)
	for app_name, mod_path, fn_name, stat_key in _finance_sync:
		if app_name not in installed:
			continue
		try:
			mod = __import__(mod_path, fromlist=[fn_name])
			stats[stat_key] = getattr(mod, fn_name)(save=True, rebuild=True)
		except Exception:
			frappe.log_error(frappe.get_traceback(), f"Omnexa: sync {stat_key} workspace menu")
	_realty_sync = (
		("erpgenex_property_mgmt", "erpgenex_property_mgmt.workspace.pm_workspace", "sync_pm_workspace_menu", "property_mgmt"),
		("erpgenex_realestate_dev", "erpgenex_realestate_dev.workspace.rd_workspace", "sync_rd_workspace_menu", "realestate_dev"),
		("erpgenex_realestate_sales", "erpgenex_realestate_sales.workspace.rs_workspace", "sync_rs_workspace_menu", "realestate_sales"),
		("erpgenex_maintenance_core", "erpgenex_maintenance_core.workspace.mc_workspace", "sync_mc_workspace_menu", "maintenance_core"),
		("erpgenex_legal", "erpgenex_legal.legal_workspace", "sync_legal_workspace_menu", "legal"),
		("omnexa_operational_risk", "omnexa_operational_risk.workspace.or_workspace", "sync_or_workspace_menu", "operational_risk"),
		("omnexa_einvoice", "omnexa_einvoice.workspace.ei_workspace", "sync_ei_workspace_menu", "einvoice"),
	)
	for app_name, mod_path, fn_name, stat_key in _realty_sync:
		if app_name not in installed:
			continue
		try:
			mod = __import__(mod_path, fromlist=[fn_name])
			stats[stat_key] = getattr(mod, fn_name)(save=True, rebuild=True)
		except Exception:
			frappe.log_error(frappe.get_traceback(), f"Omnexa: sync {stat_key} workspace menu")
	if "omnexa_edms" in installed:
		try:
			from omnexa_edms.workspace.edms_workspace import sync_edms_workspace_menu

			stats["edms"] = sync_edms_workspace_menu(save=True, rebuild=True)
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Omnexa: sync EDMS workspace menu")
	try:
		from omnexa_core.omnexa_core.utils.workspace_report_sync import sync_all_registered_workspace_reports

		stats["workspace_reports"] = sync_all_registered_workspace_reports(save=True)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: sync workspace reports")
	return stats


def run_workspace_desk_sync():
	"""Guided setup + control-tower desk (KPIs, charts, Operations) after all apps exist.

	Called from `after_migrate`, `after_install`, and `after_any_app_install` (Frappe hook) so
	new sites and later `bench install-app` runs do not require
	`bench execute ... sync_all_workspace_kpi_layout` manually.
	"""
	try:
		from omnexa_core.workspace_onboarding_sync import enable_onboarding_setting, sync_workspace_database

		enable_onboarding_setting()
		# Must run before control-tower so Module Onboarding rows exist when desk content is rebuilt
		# (Operations / Reports / KPIs / Charts + Guided setup widget use the same onboarding id).
		sync_workspace_database()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: workspace onboarding sync")
	try:
		from omnexa_core.workspace_link_prune import prune_all_workspaces_stale_references

		prune_all_workspaces_stale_references()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: prune_all_workspaces_stale_references")
	try:
		from omnexa_core.omnexa_core.workspace_control_tower import (
			prune_invalid_workspace_kpi_artifacts,
			sync_all_workspace_kpi_layout,
		)

		prune_invalid_workspace_kpi_artifacts()
		sync_all_workspace_kpi_layout()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: sync_all_workspace_kpi_layout")
	sync_vertical_app_workspace_menus()
	try:
		from omnexa_core.workspace_erpgenex_realty import ensure_erpgenex_realty_workspace_experience

		ensure_erpgenex_realty_workspace_experience()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: ensure Erpgenex realty workspaces")


def after_any_app_install(app_name: str):
	"""Re-build desks whenever another app is installed (doctypes + workspace specs may be new).

	Skipped during batched `install_required_site_apps` (defer flag) and right after
	`omnexa_core` itself because `after_install` already runs a full desk sync.
	"""
	if not app_name or app_name in ("frappe", "omnexa_core"):
		return
	if getattr(frappe.flags, "omnexa_suppress_after_app_workspace_sync", False):
		return
	try:
		from omnexa_core.omnexa_core.activity_manifest import sync_activity_manifests

		sync_activity_manifests(app_name)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa Core: activity manifest sync")
	run_workspace_desk_sync()



def ensure_default_activity():
	"""Seed the canonical dynamic ``general`` Activity.

	Transactional docs auto-receive the company activity (``General`` by
	default). Without this record every save fails link validation, and the
	record must stay ``is_system=0`` — static activities are blocked from
	operational documents by ``static_activity_guard``.
	"""
	try:
		if frappe.db.exists("Activity", "general"):
			return
		doc = frappe.get_doc(
			{
				"doctype": "Activity",
				"activity_code": "general",
				"activity_name_en": "General",
				"activity_name_ar": "عام",
				"status": "Active",
				"is_system": 0,
				"sector": "general",
			}
		)
		doc.insert(ignore_permissions=True)
		frappe.db.commit()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa Core: ensure default activity")

def after_install():
	enforce_supported_frappe_version()
	ensure_global_defaults_compat()
	install_required_site_apps()
	if (
		getattr(frappe.flags, "omnexa_stack_installed_new_apps", False)
		and _auto_final_migrate_after_stack_bootstrap_enabled()
	):
		_maybe_run_full_site_migration_for_stack()
	ensure_omnexa_roles()
	apply_default_branding()
	ensure_default_activity()
	run_site_hardening_after_app_changes()
	if _auto_bench_build_after_core_bootstrap_enabled():
		_maybe_run_bench_build_best_effort()


def after_migrate():
	enforce_supported_frappe_version()
	try:
		from omnexa_core.omnexa_core.scoped_website_assets import clear_scoped_website_assets_cache

		clear_scoped_website_assets_cache()
	except Exception:
		pass
	try:
		from omnexa_core.omnexa_core.session_guard import apply_session_guard, purge_corrupt_sessions

		apply_session_guard()
		purge_corrupt_sessions()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa Core: session guard")
	ensure_global_defaults_compat()
	# Keep stack complete even after omnexa_core is already installed.
	# `bench install-app omnexa_core` exits early with "already installed",
	# so we enforce missing app install during migrate as a safe re-entry point.
	install_required_site_apps()
	ensure_omnexa_roles()
	apply_default_branding()
	run_site_hardening_after_app_changes()
	try:
		from omnexa_core.omnexa_core.access_mgmt.templates import seed_role_templates

		seed_role_templates()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa Core: role template seed")
	try:
		ensure_default_activity()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa Core: ensure default activity")
	try:
		from omnexa_core.omnexa_core.activity_manifest import sync_activity_manifests

		sync_activity_manifests()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa Core: activity manifest sync")
	try:
		from omnexa_core.omnexa_core.sidebar_freeze import enforce_sidebar_snapshot, sidebar_freeze_active

		if sidebar_freeze_active():
			enforce_sidebar_snapshot()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa Core: sidebar freeze enforcement")


def run_site_hardening_after_app_changes():
	"""Run all site-side fixes so fresh installs and migrations behave the same."""
	ensure_company_branding_fields()
	ensure_global_supporting_attachment_fields()
	ensure_procurement_enterprise_fields()
	ensure_inventory_enterprise_fields()
	ensure_retail_item_fields()
	ensure_finance_enterprise_fields()
	ensure_finance_borrower_document_bootstrap()
	ensure_wave6_global_leader_bootstrap()
	ensure_finance_workcenter_bootstrap()
	ensure_project_contract_link_compat()
	remove_legacy_people_workspace()
	remove_legacy_finance_workspace()
	remove_legacy_finance_group_stub_workspaces()
	run_workspace_desk_sync()
	ensure_default_sidebar_workspace_order()
	_run_isolation_maintenance()
	ensure_unified_list_view_columns()
	try:
		from omnexa_core.omnexa_core.navbar_scope_fields import ensure_navbar_scope_fields_hidden

		ensure_navbar_scope_fields_hidden()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: hide navbar scope form fields")
	try:
		from omnexa_core.omnexa_core.org_scope_fields import ensure_org_scope_fields

		ensure_org_scope_fields()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa Core: ensure org scope fields")
	try:
		from omnexa_core.omnexa_core.universal_print_format import ensure_universal_print_formats

		ensure_universal_print_formats()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa Core: ensure universal print formats")
	ensure_default_workspace_dashboard()
	ensure_dashboard_compliance_cards()
	ensure_dashboard_inventory_cards()
	backfill_bank_statement_line_company()
	ensure_dashboard_finance_cards()
	ensure_finance_workflow_templates()
	try:
		from omnexa_core.omnexa_core.finance_demo.finance_group_workspace import sync_finance_group_home

		sync_finance_group_home()
		from omnexa_core.omnexa_core.finance_demo.finance_group_sidebar import sync_finance_group_sidebar

		sync_finance_group_sidebar()
		try:
			from omnexa_core.omnexa_core.sector_sidebar_sync import sync_sector_sidebar

			sync_sector_sidebar(save=False)
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Omnexa: sync_sector_sidebar")
		try:
			from omnexa_core.omnexa_core.finance_demo.finance_vertical_bpe import sync_all_finance_vertical_bpe

			sync_all_finance_vertical_bpe()
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Omnexa: sync_all_finance_vertical_bpe")
		try:
			from omnexa_core.omnexa_core.industry_solutions.industry_solutions_workspace import sync_industry_solutions_home

			sync_industry_solutions_home()
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Omnexa: sync_industry_solutions_home")
		try:
			from omnexa_core.omnexa_core.finance_demo.bootstrap_finance_portals import bootstrap_finance_portal_pages

			bootstrap_finance_portal_pages()
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Omnexa: bootstrap_finance_portal_pages")
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: sync Finance Group home workspace")
	ensure_global_print_design_system()
	ensure_erpgenex_report_print_assets()
	ensure_accounting_report_json_filters()
	ensure_w4_inferred_report_json_filters()
	ensure_link_title_policy_defaults()
	ensure_company_activity_select_options()
	ensure_pdf_arabic_fonts()
	ensure_site_runtime_ready()


# Fonts required for Arabic PDF output via wkhtmltopdf/fontconfig.
# Cairo is the primary Arabic print face used by the print design system;
# Amiri is kept as a fallback. Static per-subset TTFs from fontsource so
# wkhtmltopdf (old WebKit) can embed them — variable fonts are avoided.
PDF_ARABIC_FONT_FILES = {
	"Cairo-arabic-400.ttf": "https://cdn.jsdelivr.net/fontsource/fonts/cairo@latest/arabic-400-normal.ttf",
	"Cairo-arabic-700.ttf": "https://cdn.jsdelivr.net/fontsource/fonts/cairo@latest/arabic-700-normal.ttf",
	"Cairo-latin-400.ttf": "https://cdn.jsdelivr.net/fontsource/fonts/cairo@latest/latin-400-normal.ttf",
	"Cairo-latin-700.ttf": "https://cdn.jsdelivr.net/fontsource/fonts/cairo@latest/latin-700-normal.ttf",
	"Amiri-Regular.ttf": "https://github.com/google/fonts/raw/main/ofl/amiri/Amiri-Regular.ttf",
	"Amiri-Bold.ttf": "https://github.com/google/fonts/raw/main/ofl/amiri/Amiri-Bold.ttf",
}


def ensure_pdf_arabic_fonts():
	"""Install Arabic-capable fonts for server-side PDF rendering.

	wkhtmltopdf resolves fonts through fontconfig; stock Linux images ship
	only DejaVu, which lacks proper Arabic glyphs — Arabic PDF text renders
	as tofu boxes. Downloads Cairo (primary, matches print CSS stacks) and
	Amiri (fallback) into the frappe user's font dir. No sudo required and
	fully portable: runs on every install/migrate on any server.
	"""
	try:
		font_dir = Path(os.path.expanduser("~/.local/share/fonts"))
		if (font_dir / "Cairo-arabic-400.ttf").exists():
			return
		# Skip download entirely if a proper Arabic font is already present.
		try:
			out = subprocess.run(
				["fc-list", ":lang=ar", "family"],
				capture_output=True,
				text=True,
				timeout=15,
			).stdout or ""
			if out and "Amiri" in out or "Cairo" in out or "Noto" in out or "Scheherazade" in out:
				return
		except Exception:
			pass
		font_dir.mkdir(parents=True, exist_ok=True)
		for fname, url in PDF_ARABIC_FONT_FILES.items():
			dest = font_dir / fname
			if dest.exists():
				continue
			try:
				req = Request(url, headers={"User-Agent": "erpgenex-font-bootstrap"})
				with urlopen(req, timeout=30) as resp:
					dest.write_bytes(resp.read())
			except Exception:
				frappe.log_error(frappe.get_traceback(), f"Omnexa Core: pdf font {fname}")
		try:
			subprocess.run(["fc-cache", "-f", str(font_dir)], timeout=60, check=False)
		except Exception:
			pass
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa Core: pdf arabic fonts")


def ensure_global_print_design_system():
	"""Apply a single print design system default across all modules/reports."""
	try:
		from omnexa_core.global_print_design import ensure_global_print_design_system as _ensure

		_ensure()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: ensure global print design system")


def ensure_erpgenex_report_print_assets():
	"""Letter head + HTML print templates for ErpGenEx Script Reports."""
	try:
		from omnexa_core.omnexa_core.report_print.link_reports import ensure_erpgenex_report_print_assets as _ensure

		_ensure()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: ensure_erpgenex_report_print_assets")


def ensure_accounting_report_json_filters():
	"""Desk filters on top financial Script Reports (W1-5 / FIELD-07)."""
	try:
		from omnexa_core.omnexa_core.report_print.sync_json_filters import ensure_accounting_report_json_filters as _ensure

		_ensure()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: ensure_accounting_report_json_filters")


def ensure_w4_inferred_report_json_filters():
	"""Infer Desk filters for all ErpGenEx Script Reports from Python."""
	try:
		from omnexa_core.omnexa_core.report_print.infer_report_filters import ensure_all_erpgenex_report_json_filters as _ensure

		_ensure()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: ensure_all_erpgenex_report_json_filters")


def ensure_link_title_policy_defaults():
	"""Force human-readable link titles instead of internal IDs."""
	try:
		from omnexa_core.omnexa_core.link_titles import ensure_link_title_policy_defaults as _ensure

		_ensure()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: ensure link title policy defaults")


def ensure_company_activity_select_options():
	"""Keep Company business/industry Select options aligned (Hotel Assets vertical, etc.).

	Frappe stores Select ``options`` on ``DocField``; sites that migrated before new values
	were added keep stale lists until DocField rows are updated.
	"""
	marker = "Hotel Assets (إدارة أصول الفنادق)"
	canonical = (
		"\nGeneral\nBakeries (مخابز)\nConstruction\nEngineering Consulting\nHealthcare\nEducation\n"
		"Manufacturing\nAgriculture\nTourism\nHotel Assets (إدارة أصول الفنادق)\nTrading\nServices\n"
		"Financial Services\nStatutory Audit"
	)
	try:
		if not frappe.db.exists("DocType", "Company"):
			return

		def _merge_options(current: str) -> str:
			if marker in current:
				return current
			needle = "Tourism\nTrading"
			if needle in current:
				return current.replace(needle, f"Tourism\n{marker}\nTrading", 1)
			return canonical

		for fieldname in ("business_activity", "industry_sector", "production_demo_activity"):
			name = frappe.db.get_value("DocField", {"parent": "Company", "fieldname": fieldname
	}, "name")
			if not name:
				continue
			current = frappe.db.get_value("DocField", name, "options") or ""
			updated = _merge_options(current)
			if updated != current:
				frappe.db.set_value("DocField", name, "options", updated, update_modified=False)

			# Customize Form stores overrides here; stale options hide new activities in Desk.
			ps_name = frappe.db.get_value(
				"Property Setter",
				{"doc_type": "Company", "field_name": fieldname, "property": "options"
	},
				"name",
			)
			if ps_name:
				ps_val = frappe.db.get_value("Property Setter", ps_name, "value") or ""
				ps_merged = _merge_options(ps_val)
				if ps_merged != ps_val:
					frappe.db.set_value("Property Setter", ps_name, "value", ps_merged, update_modified=False)

		frappe.clear_cache(doctype="Company")
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: ensure_company_activity_select_options")


def ensure_unified_list_view_columns():
	"""Standardize list view columns across doctypes (best-effort)."""
	try:
		from omnexa_core.omnexa_core.listview_unifier import apply_unified_list_view_columns

		apply_unified_list_view_columns()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: unified listview columns")


def ensure_default_workspace_dashboard():
	"""Set default landing page to /app/dashboard by setting User.default_workspace."""
	try:
		if not frappe.db.exists("Workspace", "Dashboard"):
			return
		# Apply to system users only (non Website User) and force default workspace.
		frappe.db.sql(
			"""
			UPDATE `tabUser`
			SET default_workspace = 'Dashboard'
			WHERE user_type != 'Website User'
			  AND enabled = 1
			"""
		)
		# Ensure Administrator always lands on Dashboard.
		frappe.db.set_value("User", "Administrator", "default_workspace", "Dashboard", update_modified=False)
		frappe.db.commit()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: ensure default workspace dashboard")


def ensure_dashboard_compliance_cards():
	"""Seed default compliance KPIs into Dashboard workspace (best-effort)."""
	try:
		if not frappe.db.exists("Workspace", "Dashboard"):
			return
		if not frappe.db.exists("DocType", "Number Card"):
			return

		def upsert_card(label: str, filters: list[tuple[str, str, str]]):
			"""Keep filters in sync on migrate (global scope — payloads may omit company)."""
			fj = dumps(filters, separators=(",", ":"))
			card_name = frappe.db.get_value("Number Card", {"label": label
	}, "name")
			if card_name:
				frappe.db.set_value("Number Card", card_name, "filters_json", fj)
				return card_name
			doc = frappe.get_doc(
				{
					"doctype": "Number Card",
					"label": label,
					"type": "Document Type",
					"document_type": "Error Log",
					"function": "Count",
					"filters_json": fj,
					"module": "Omnexa Core",
					"is_public": 1,
					"show_percentage_stats": 1,
					"stats_time_interval": "Daily",
					"show_full_number": 1
	}
			)
			doc.insert(ignore_permissions=True)
			return doc.name

		upsert_card("Compliance Exceptions", [["method", "=", "Global Compliance Guard"]])
		upsert_card(
			"Compliance Exceptions (IFRS)",
			[["method", "=", "Global Compliance Guard"], ["error", "like", "%IFRS%"]],
		)
		upsert_card(
			"Compliance Exceptions (Tax)",
			[["method", "=", "Global Compliance Guard"], ["error", "like", "%Tax Rule%"]],
		)
		frappe.db.commit()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: ensure dashboard compliance cards")


def ensure_dashboard_inventory_cards():
	"""Seed default inventory KPIs into Dashboard workspace (best-effort)."""
	try:
		if not frappe.db.exists("Workspace", "Dashboard"):
			return
		if not frappe.db.exists("DocType", "Number Card"):
			return

		def upsert_card(label: str, filters: list[tuple[str, str, str]]):
			fj = dumps(filters, separators=(",", ":"))
			card_name = frappe.db.get_value("Number Card", {"label": label
	}, "name")
			if card_name:
				frappe.db.set_value("Number Card", card_name, "filters_json", fj)
				return card_name
			doc = frappe.get_doc(
				{
					"doctype": "Number Card",
					"label": label,
					"type": "Document Type",
					"document_type": "Item",
					"function": "Count",
					"filters_json": fj,
					"module": "Omnexa Core",
					"is_public": 1,
					"show_percentage_stats": 1,
					"stats_time_interval": "Daily",
					"show_full_number": 1
	}
			)
			doc.insert(ignore_permissions=True)
			return doc.name

		upsert_card("Inventory Stock Items", [["is_stock_item", "=", "1"], ["disabled", "=", "0"]])
		upsert_card("Inventory Low Stock Items", [["is_stock_item", "=", "1"], ["disabled", "=", "0"], ["current_stock_qty", "<=", "0"]])
		upsert_card("Inventory Reorder Needed", [["is_stock_item", "=", "1"], ["disabled", "=", "0"], ["reorder_level", ">", "0"]])
		frappe.db.commit()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: ensure dashboard inventory cards")


def backfill_bank_statement_line_company():
	"""Copy Company from Bank Statement Import onto each line for KPI filters (non-destructive)."""
	try:
		if not frappe.db.exists("DocType", "Bank Statement Line"):
			return
		if not frappe.db.has_column("Bank Statement Line", "company"):
			return
		frappe.db.sql(
			"""
			update `tabBank Statement Line` child
			inner join `tabBank Statement Import` par
				on par.name = child.parent and child.parenttype = %s
			set child.company = par.company
			where ifnull(child.company, '') = ''
			   or child.company != par.company
			""",
			("Bank Statement Import",),
		)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: backfill bank statement line company")


def ensure_dashboard_finance_cards():
	"""Seed finance control KPIs into Dashboard workspace (best-effort)."""
	try:
		if not frappe.db.exists("Workspace", "Dashboard"):
			return
		if not frappe.db.exists("DocType", "Number Card"):
			return

		default_company = ""
		try:
			default_company = (frappe.db.get_single_value("Global Defaults", "default_company") or "").strip()
		except Exception:
			default_company = ""

		def upsert_error_log_card(label: str, filters: list[tuple[str, str, str]]):
			card_filters = list(filters or [])
			if default_company:
				card_filters.append(["error", "like", f'%\"company\": \"{default_company
	}\"%'])
			fj = dumps(card_filters, separators=(",", ":"))
			card_name = frappe.db.get_value("Number Card", {"label": label
	}, "name")
			if card_name:
				frappe.db.set_value("Number Card", card_name, "filters_json", fj)
				return card_name
			doc = frappe.get_doc(
				{
					"doctype": "Number Card",
					"label": label,
					"type": "Document Type",
					"document_type": "Error Log",
					"function": "Count",
					"filters_json": fj,
					"module": "Omnexa Core",
					"is_public": 1,
					"show_percentage_stats": 1,
					"stats_time_interval": "Daily",
					"show_full_number": 1
	}
			)
			doc.insert(ignore_permissions=True)
			return doc.name

		upsert_error_log_card(
			"Finance Control Violations",
			[
				["method", "=", "Global Compliance Guard"],
				["error", "like", "%FINANCE_%"],
			],
		)
		upsert_error_log_card(
			"Finance SoD Blocks",
			[
				["method", "=", "Global Compliance Guard"],
				["error", "like", "%SoD policy%"],
			],
		)
		# Unmatched statement lines; scoped by default company when set (see `company` on child row).
		if frappe.db.exists("DocType", "Bank Statement Line"):
			bank_filters: list[tuple[str, str, str]] = [["match_status", "=", "Unmatched"]]
			if default_company:
				bank_filters.append(["company", "=", default_company])
			fj_bank = dumps(bank_filters, separators=(",", ":"))
			bank_card = frappe.db.get_value("Number Card", {"label": "Bank Unmatched Statement Lines"
	}, "name")
			if bank_card:
				frappe.db.set_value("Number Card", bank_card, "filters_json", fj_bank)
			else:
				doc = frappe.get_doc(
					{
						"doctype": "Number Card",
						"label": "Bank Unmatched Statement Lines",
						"type": "Document Type",
						"document_type": "Bank Statement Line",
						# Bank Statement Line is a child table — Number Card
						# validation requires its parent DocType.
						"parent_document_type": "Bank Statement Import",
						"function": "Count",
						"filters_json": fj_bank,
						"module": "Omnexa Core",
						"is_public": 1,
						"show_percentage_stats": 1,
						"stats_time_interval": "Daily",
						"show_full_number": 1
	}
				)
				doc.insert(ignore_permissions=True)

		frappe.db.commit()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: ensure dashboard finance cards")


def ensure_procurement_enterprise_fields():
	"""Add enterprise purchasing fields (supplier + PO lines) without breaking standard doctypes."""
	try:
		custom_fields_map = {}

		if frappe.db.exists("DocType", "Supplier"):
			meta = frappe.get_meta("Supplier")
			anchor = _last_insert_anchor_fieldname("Supplier")
			if anchor and not meta.has_field("supplier_name_ar"):
				custom_fields_map.setdefault("Supplier", []).extend(
					[
						{
							"fieldname": "enterprise_section",
							"label": "Enterprise Procurement",
							"fieldtype": "Section Break",
							"insert_after": anchor
	},
						{
							"fieldname": "supplier_name_ar",
							"label": "Supplier Name (Arabic)",
							"fieldtype": "Data",
							"insert_after": "enterprise_section"
	},
						{
							"fieldname": "supplier_category",
							"label": "Supplier Category",
							"fieldtype": "Link",
							"options": "Supplier Category",
							"insert_after": "supplier_name_ar"
	},
						{
							"fieldname": "is_vat_registered",
							"label": "VAT Registered",
							"fieldtype": "Check",
							"default": "0",
							"insert_after": "supplier_category"
	},
						{
							"fieldname": "trn",
							"label": "TRN / VAT Registration No.",
							"fieldtype": "Data",
							"depends_on": "eval:doc.is_vat_registered==1",
							"insert_after": "is_vat_registered"
	},
						{
							"fieldname": "credit_limit",
							"label": "Credit Limit",
							"fieldtype": "Currency",
							"insert_after": "trn"
	},
						{
							"fieldname": "performance_rating",
							"label": "Performance Rating (0-5)",
							"fieldtype": "Float",
							"precision": "2",
							"insert_after": "credit_limit"
	},
					]
				)

		# Line-level enterprise fields for Purchase Order Item.
		if frappe.db.exists("DocType", "Purchase Order Item"):
			meta = frappe.get_meta("Purchase Order Item")
			anchor = _last_insert_anchor_fieldname("Purchase Order Item")
			if anchor and not meta.has_field("schedule_date"):
				custom_fields_map.setdefault("Purchase Order Item", []).extend(
					[
						{
							"fieldname": "schedule_date",
							"label": "Delivery Schedule Date",
							"fieldtype": "Date",
							"insert_after": anchor
	},
						{
							"fieldname": "warehouse",
							"label": "Warehouse",
							"fieldtype": "Link",
							"options": "Warehouse",
							"insert_after": "schedule_date"
	},
						{
							"fieldname": "discount_percentage",
							"label": "Discount %",
							"fieldtype": "Float",
							"precision": "2",
							"default": "0",
							"insert_after": "warehouse"
	},
						{
							"fieldname": "tax_rule",
							"label": "Tax Rule",
							"fieldtype": "Link",
							"options": "Tax Rule",
							"insert_after": "discount_percentage"
	},
					]
				)

		# Approval helper fields (optional enforcement via feature flags).
		for dt in ("Purchase Order", "Purchase Invoice"):
			if not frappe.db.exists("DocType", dt):
				continue
			meta = frappe.get_meta(dt)
			anchor = _last_insert_anchor_fieldname(dt)
			if not anchor:
				continue
			if not meta.has_field("required_approver_role"):
				custom_fields_map.setdefault(dt, []).extend(
					[
						{
							"fieldname": "approval_section",
							"label": "Approvals",
							"fieldtype": "Section Break",
							"insert_after": anchor,
							"collapsible": 1
	},
						{
							"fieldname": "required_approver_role",
							"label": "Required Approver Role",
							"fieldtype": "Link",
							"options": "Role",
							"read_only": 1,
							"insert_after": "approval_section"
	},
					]
				)

		# Quotation reference field on Purchase Order (optional, for traceability).
		if frappe.db.exists("DocType", "Purchase Order"):
			meta = frappe.get_meta("Purchase Order")
			anchor = _last_insert_anchor_fieldname("Purchase Order")
			if anchor and not meta.has_field("purchase_quotation"):
				custom_fields_map.setdefault("Purchase Order", []).append(
					{
						"fieldname": "purchase_quotation",
						"label": "Purchase Quotation",
						"fieldtype": "Link",
						"options": "Purchase Quotation",
						"insert_after": anchor
	}
				)

		if custom_fields_map:
			_create_custom_fields(custom_fields_map, update=True)
			frappe.db.commit()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: ensure_procurement_enterprise_fields")


def ensure_inventory_enterprise_fields():
	"""Add enterprise inventory fields to Item/Warehouse/Stock Entry (non-breaking)."""
	try:
		custom_fields_map = {}

		if frappe.db.exists("DocType", "Item"):
			meta = frappe.get_meta("Item")
			if not meta.has_field("item_name_ar"):
				custom_fields_map.setdefault("Item", []).extend(
					[
						{"fieldname": "item_name_ar", "label": "Item Name (Arabic)", "fieldtype": "Data", "insert_after": "item_name"
	},
						{"fieldname": "barcode", "label": "Barcode", "fieldtype": "Data", "insert_after": "item_name_ar"
	},
						{"fieldname": "item_description", "label": "Description", "fieldtype": "Small Text", "insert_after": "barcode"
	},
						{"fieldname": "standard_selling_rate", "label": "Standard Selling Rate", "fieldtype": "Currency", "insert_after": "is_sales_item"
	},
						{"fieldname": "default_sales_account", "label": "Default Sales Account", "fieldtype": "Link", "options": "Chart of Account", "insert_after": "standard_selling_rate"
	},
						{"fieldname": "standard_purchase_rate", "label": "Standard Purchase Rate", "fieldtype": "Currency", "insert_after": "is_purchase_item"
	},
						{"fieldname": "default_purchase_account", "label": "Default Purchase Account", "fieldtype": "Link", "options": "Chart of Account", "insert_after": "standard_purchase_rate"
	},
						{"fieldname": "default_warehouse", "label": "Default Warehouse", "fieldtype": "Link", "options": "Warehouse", "insert_after": "current_stock_qty"
	},
						{"fieldname": "reorder_level", "label": "Reorder Level", "fieldtype": "Float", "default": "0", "insert_after": "default_warehouse"
	},
						{"fieldname": "safety_stock", "label": "Safety Stock", "fieldtype": "Float", "default": "0", "insert_after": "reorder_level"
	},
						{
							"fieldname": "valuation_method",
							"label": "Valuation Method",
							"fieldtype": "Select",
							"options": "FIFO\nWeighted Average",
							"default": "FIFO",
							"insert_after": "safety_stock"
	},
						{"fieldname": "has_serial_no", "label": "Track Serial Numbers", "fieldtype": "Check", "default": "0", "insert_after": "has_batch_no"
	},
						{"fieldname": "tab_break_accounts", "label": "Accounts & Costing", "fieldtype": "Tab Break", "insert_after": "requires_dynamic_composition"
	},
						{"fieldname": "default_expense_account", "label": "Default Expense Account", "fieldtype": "Link", "options": "Chart of Account", "insert_after": "tab_break_accounts"
	},
						{"fieldname": "item_cost_center", "label": "Cost Center", "fieldtype": "Link", "options": "Cost Center", "insert_after": "default_expense_account"
	},
						{"fieldname": "tab_break_attachments", "label": "Attachments", "fieldtype": "Tab Break", "insert_after": "item_cost_center"
	},
						{"fieldname": "qr_code", "label": "QR Code", "fieldtype": "Data", "insert_after": "tab_break_attachments"
	},
						{"fieldname": "supporting_attachment", "label": "Supporting Attachment", "fieldtype": "Attach", "insert_after": "qr_code"
	},
					]
				)

		if frappe.db.exists("DocType", "Warehouse"):
			meta = frappe.get_meta("Warehouse")
			anchor = _last_insert_anchor_fieldname("Warehouse")
			if anchor and not meta.has_field("warehouse_type"):
				custom_fields_map.setdefault("Warehouse", []).extend(
					[
						{"fieldname": "warehouse_enterprise_section", "label": "Enterprise Warehouse", "fieldtype": "Section Break", "insert_after": anchor
	},
						{"fieldname": "branch", "label": "Branch", "fieldtype": "Link", "options": "Branch", "insert_after": "warehouse_enterprise_section"
	},
						{
							"fieldname": "warehouse_type",
							"label": "Warehouse Type",
							"fieldtype": "Select",
							"options": "Main\nSub\nTransit\nPOS",
							"default": "Main",
							"insert_after": "branch"
	},
						{"fieldname": "capacity_qty", "label": "Capacity (Qty)", "fieldtype": "Float", "insert_after": "warehouse_type"
	},
						{"fieldname": "location_code", "label": "Location/Bin Code", "fieldtype": "Data", "insert_after": "capacity_qty"
	},
					]
				)

		if frappe.db.exists("DocType", "Stock Entry"):
			meta = frappe.get_meta("Stock Entry")
			anchor = _last_insert_anchor_fieldname("Stock Entry")
			if anchor and not meta.has_field("entry_type"):
				custom_fields_map.setdefault("Stock Entry", []).extend(
					[
						{"fieldname": "inventory_control_section", "label": "Inventory Controls", "fieldtype": "Section Break", "insert_after": anchor, "collapsible": 1
	},
						{
							"fieldname": "entry_type",
							"label": "Entry Type",
							"fieldtype": "Select",
							"options": "Standard\nStock Adjustment\nOpening Stock",
							"default": "Standard",
							"insert_after": "inventory_control_section"
	},
						{
							"fieldname": "adjustment_reason",
							"label": "Adjustment Reason",
							"fieldtype": "Link",
							"options": "Stock Adjustment Reason",
							"depends_on": "eval:doc.entry_type=='Stock Adjustment' || doc.entry_type=='Opening Stock'",
							"insert_after": "entry_type"
	},
						{"fieldname": "quality_check_required", "label": "Quality Check Required", "fieldtype": "Check", "default": "0", "insert_after": "adjustment_reason"
	},
						{"fieldname": "transfer_request", "label": "Transfer Request", "fieldtype": "Link", "options": "Stock Transfer Request", "insert_after": "quality_check_required"
	},
					]
				)

		if custom_fields_map:
			_create_custom_fields(custom_fields_map, update=True)
			frappe.db.commit()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: ensure_inventory_enterprise_fields")


def ensure_retail_item_fields():
	"""Idempotently ensure Item custom fields used by the retail POS catalog.

	The bulk block in ``ensure_inventory_enterprise_fields`` only runs when
	``item_name_ar`` is absent, so a site that already has the Arabic field but
	lacks a retail field would break ``get_retail_items_for_manager`` with
	"Unknown column" SQL errors. This guard checks each field independently.
	"""
	try:
		if not frappe.db.exists("DocType", "Item"):
			return
		meta = frappe.get_meta("Item")

		def _cf(fieldname, label, fieldtype, options=None, insert_after=None, **kw):
			f = {"fieldname": fieldname, "label": label, "fieldtype": fieldtype}
			if options:
				f["options"] = options
			if insert_after and meta.has_field(insert_after):
				f["insert_after"] = insert_after
			f.update(kw)
			return f

		fields = []
		if not meta.has_field("default_warehouse"):
			fields.append(_cf("default_warehouse", "Default Warehouse", "Link", options="Warehouse", insert_after="current_stock_qty"))
		if not meta.has_field("default_sales_account"):
			fields.append(_cf("default_sales_account", "Default Sales Account", "Link", options="Chart of Account", insert_after="standard_selling_rate"))
		if not meta.has_field("show_in_retail_pos"):
			fields.append(_cf("show_in_retail_pos", "Show in Retail POS", "Check", default="0"))
		if fields:
			_create_custom_fields({"Item": fields}, update=True)
			frappe.db.commit()
			frappe.clear_cache(doctype="Item")
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: ensure_retail_item_fields")


def ensure_finance_enterprise_fields():
	"""Add enterprise accounting/banking helper fields (non-breaking)."""
	try:
		custom_fields_map = {}

		if frappe.db.exists("DocType", "Journal Entry"):
			meta = frappe.get_meta("Journal Entry")
			anchor = _last_insert_anchor_fieldname("Journal Entry")
			if anchor and not meta.has_field("approval_reference"):
				custom_fields_map.setdefault("Journal Entry", []).extend(
					[
						{"fieldname": "finance_control_section", "label": "Finance Controls", "fieldtype": "Section Break", "insert_after": anchor, "collapsible": 1
	},
						{"fieldname": "approval_reference", "label": "Approval Reference", "fieldtype": "Data", "insert_after": "finance_control_section"
	},
						{"fieldname": "approved_by_user", "label": "Approved By User", "fieldtype": "Link", "options": "User", "read_only": 1, "insert_after": "approval_reference"
	},
						{"fieldname": "required_approval_level", "label": "Required Approval Level", "fieldtype": "Select", "options": "None\nManager\nCFO", "read_only": 1, "insert_after": "approved_by_user"
	},
					]
				)

		if frappe.db.exists("DocType", "Payment Entry"):
			meta = frappe.get_meta("Payment Entry")
			anchor = _last_insert_anchor_fieldname("Payment Entry")
			if anchor and not meta.has_field("cheque_no"):
				custom_fields_map.setdefault("Payment Entry", []).extend(
					[
						{"fieldname": "banking_control_section", "label": "Banking Controls", "fieldtype": "Section Break", "insert_after": anchor, "collapsible": 1
	},
						{"fieldname": "cheque_no", "label": "Cheque No.", "fieldtype": "Data", "insert_after": "banking_control_section"
	},
						{"fieldname": "cheque_date", "label": "Cheque Date", "fieldtype": "Date", "insert_after": "cheque_no"
	},
						{"fieldname": "value_date", "label": "Value Date", "fieldtype": "Date", "insert_after": "cheque_date"
	},
						{"fieldname": "required_approval_level", "label": "Required Approval Level", "fieldtype": "Select", "options": "None\nManager\nCFO", "read_only": 1, "insert_after": "value_date"
	},
						{"fieldname": "approved_by_user", "label": "Approved By User", "fieldtype": "Link", "options": "User", "read_only": 1, "insert_after": "required_approval_level"
	},
					]
				)

		if frappe.db.exists("DocType", "Bank Reconciliation"):
			meta = frappe.get_meta("Bank Reconciliation")
			anchor = _last_insert_anchor_fieldname("Bank Reconciliation")
			if anchor and not meta.has_field("import_source"):
				custom_fields_map.setdefault("Bank Reconciliation", []).extend(
					[
						{"fieldname": "statement_control_section", "label": "Statement Controls", "fieldtype": "Section Break", "insert_after": anchor, "collapsible": 1
	},
						{"fieldname": "import_source", "label": "Import Source", "fieldtype": "Select", "options": "Manual\nCSV\nAPI", "default": "Manual", "insert_after": "statement_control_section"
	},
						{"fieldname": "statement_reference", "label": "Statement Reference", "fieldtype": "Data", "insert_after": "import_source"
	},
					]
				)

		if custom_fields_map:
			_create_custom_fields(custom_fields_map, update=True)
			frappe.db.commit()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: ensure_finance_enterprise_fields")


def ensure_finance_borrower_document_bootstrap():
	"""Seed borrower document types and per-app policies after migrate."""
	try:
		from omnexa_core.omnexa_core.finance_demo.finance_borrower_documents import bootstrap_finance_borrower_documents

		bootstrap_finance_borrower_documents()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: ensure_finance_borrower_document_bootstrap")


def ensure_wave6_global_leader_bootstrap():
	"""Wave 6 — accounting matrix, global leader platform closure."""
	try:
		from omnexa_core.omnexa_core.finance_demo.finance_wave6_global_leader import bootstrap_wave6_global_leader

		bootstrap_wave6_global_leader()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: ensure_wave6_global_leader_bootstrap")


def ensure_finance_workcenter_bootstrap():
	try:
		from omnexa_core.omnexa_core.finance_demo.finance_workcenter import ensure_workcenter_page

		ensure_workcenter_page()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: ensure_finance_workcenter_bootstrap")


def ensure_finance_workflow_templates():
	"""Seed workflow templates for JE/Payment (best-effort, skip if custom workflows already exist)."""
	try:
		if not frappe.db.exists("DocType", "Workflow"):
			return

		def _has_existing(doc_type: str) -> bool:
			try:
				return bool(frappe.db.get_value("Workflow", {"document_type": doc_type, "is_active": 1
	}, "name"))
			except Exception:
				return False

		def _make_workflow(name: str, doc_type: str, states: list[dict], transitions: list[dict]):
			if _has_existing(doc_type):
				return
			if frappe.db.exists("Workflow", name):
				return
			wf = frappe.new_doc("Workflow")
			if wf.meta.has_field("workflow_name"):
				wf.workflow_name = name
			wf.document_type = doc_type
			if wf.meta.has_field("workflow_state_field"):
				wf.workflow_state_field = "workflow_state"
			if wf.meta.has_field("is_active"):
				wf.is_active = 1
			if wf.meta.has_field("send_email_alert"):
				wf.send_email_alert = 0

			for s in states:
				wf.append("states", s)
			for t in transitions:
				wf.append("transitions", t)
			wf.insert(ignore_permissions=True)
			frappe.db.commit()

		_make_workflow(
			name="Omnexa Journal Entry Approval",
			doc_type="Journal Entry",
			states=[
				{"state": "Draft", "doc_status": 0, "allow_edit": "Accounts User"
	},
				{"state": "Manager Approved", "doc_status": 0, "allow_edit": "Accounts Manager"
	},
				{"state": "CFO Approved", "doc_status": 1, "allow_edit": "CFO"
	},
			],
			transitions=[
				{"state": "Draft", "action": "Manager Review", "next_state": "Manager Approved", "allowed": "Accounts Manager"
	},
				{"state": "Manager Approved", "action": "CFO Approve", "next_state": "CFO Approved", "allowed": "CFO"
	},
			],
		)

		_make_workflow(
			name="Omnexa Payment Entry Approval",
			doc_type="Payment Entry",
			states=[
				{"state": "Draft", "doc_status": 0, "allow_edit": "Accounts User"
	},
				{"state": "Manager Approved", "doc_status": 0, "allow_edit": "Accounts Manager"
	},
				{"state": "CFO Approved", "doc_status": 1, "allow_edit": "CFO"
	},
			],
			transitions=[
				{"state": "Draft", "action": "Manager Review", "next_state": "Manager Approved", "allowed": "Accounts Manager"
	},
				{"state": "Manager Approved", "action": "CFO Approve", "next_state": "CFO Approved", "allowed": "CFO"
	},
			],
		)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: ensure_finance_workflow_templates")


def ensure_default_sidebar_workspace_order():
	"""Apply default left-sidebar workspace order across the site."""
	try:
		from omnexa_core.omnexa_core.sidebar_freeze import sidebar_freeze_active

		if sidebar_freeze_active():
			return
	except Exception:
		pass
	try:
		workspaces = frappe.get_all(
			"Workspace",
			filters={"public": 1, "is_hidden": 0
	},
			fields=["name", "title", "module", "sequence_id"],
			limit_page_length=1000,
		)
		if not workspaces:
			return

		# Requested fixed order at top (exact name/title match preferred).
		priority_buckets = [
			{"dashboard"},
			{"tax officer dashboard"},
			{"accounting"},
			{"sell"},
			{"buy"},
			{"stock"},
			{"fixed assets"},
			{"hr"},
			{"commerce"},
		]

		def norm(text):
			return (text or "").strip().lower()

		def workspace_tokens(ws):
			# For the top fixed order, match by workspace identity (name/title), not module.
			out = set()
			for key in ("name", "title"):
				val = norm(ws.get(key))
				if not val:
					continue
				out.add(val)
				for part in val.replace("-", " ").replace("_", " ").split():
					if len(part) > 1:
						out.add(part)
			return out

		used = set()
		ordered = []
		for bucket in priority_buckets:
			pick = None
			for ws in workspaces:
				if ws["name"] in used:
					continue
				if norm(ws.get("name")) in bucket or norm(ws.get("title")) in bucket:
					pick = ws
					break
			if pick is None:
				for ws in workspaces:
					if ws["name"] in used:
						continue
					if workspace_tokens(ws) & bucket:
						pick = ws
						break
			if pick is not None:
				ordered.append(pick)
				used.add(pick["name"])

		remaining = [ws for ws in workspaces if ws["name"] not in used]

		# Logical fallback by app install order (from installed apps list), then previous sequence/title.
		installed_apps = frappe.get_installed_apps()
		app_rank = {app: idx for idx, app in enumerate(installed_apps)}
		module_rows = frappe.get_all("Module Def", fields=["name", "app_name"], limit_page_length=2000)
		module_to_app = {row.name: row.app_name for row in module_rows}

		def remaining_sort_key(ws):
			app_name = module_to_app.get(ws.get("module"))
			return (
				app_rank.get(app_name, 10_000),
				float(ws.get("sequence_id") or 9999),
				norm(ws.get("title")) or norm(ws.get("name")),
			)

		remaining.sort(key=remaining_sort_key)
		ordered.extend(remaining)

		# Flat-sidebar groups always sit at the end: Settings, then Admin.
		tail_buckets = [{"settings"}, {"admin", "administration"}]

		def tail_rank(ws):
			tokens = workspace_tokens(ws)
			for idx, bucket in enumerate(tail_buckets):
				if tokens & bucket:
					return idx
			return len(tail_buckets)

		tail_items = [ws for ws in ordered if tail_rank(ws) < len(tail_buckets)]
		ordered = [ws for ws in ordered if tail_rank(ws) == len(tail_buckets)]
		ordered.extend(sorted(tail_items, key=tail_rank))

		for idx, ws in enumerate(ordered, start=1):
			frappe.db.set_value("Workspace", ws["name"], "sequence_id", idx, update_modified=False)

		frappe.db.commit()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: ensure default sidebar workspace order")


def ensure_site_runtime_ready():
	"""Prevent stale 'Updating / 503' after app install on fresh environments.

	Some benches keep maintenance/scheduler flags from earlier operations in common/site config.
	Force site runtime to ready state after successful install/migrate flows.
	"""
	try:
		update_site_config("maintenance_mode", 0)
		update_site_config("pause_scheduler", 0)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: clear maintenance/pause flags")

	try:
		from frappe.utils.scheduler import enable_scheduler

		enable_scheduler()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: enable scheduler")


def ensure_required_apps_are_registered():
	"""Ensure required apps are present in sites/apps.txt when app folders exist."""
	bench_path = Path(get_bench_path())
	apps_txt = bench_path / "sites" / "apps.txt"
	apps_dir = bench_path / "apps"
	if not apps_txt.exists() or not apps_dir.exists():
		return

	raw_text = apps_txt.read_text(encoding="utf-8")
	lines = raw_text.splitlines()
	current = _repair_apps_txt_entries(lines)
	normalized_text = ("\n".join(current) + "\n") if current else ""
	if normalized_text != raw_text:
		apps_txt.write_text(normalized_text, encoding="utf-8")

	missing_in_txt = []
	for app in _target_site_apps():
		if app in current:
			continue
		if (apps_dir / app).exists():
			missing_in_txt.append(app)

	if not missing_in_txt:
		return

	with apps_txt.open("a", encoding="utf-8") as f:
		# Ensure previous line is terminated to avoid concatenated app names.
		if apps_txt.stat().st_size > 0:
			with apps_txt.open("rb") as r:
				r.seek(-1, 2)
				if r.read(1) != b"\n":
					f.write("\n")
		for app in missing_in_txt:
			f.write(f"{app}\n")


def _walk_required_app_dependency_slugs(seed_apps: list[str]) -> list[str]:
	"""Return unique app slugs reachable via ``required_apps`` hooks (breadth-first).

	Frappe's ``install_app`` installs ``required_apps`` first. If a dependency exists on disk
	but its slug is absent from ``sites/apps.txt``, ``parse_app_name(dep)`` wrongly falls
	through to GitHub tag parsing and raises ``InvalidRemoteException``.
	"""
	order: list[str] = []
	seen: set[str] = set()
	queue = [a.strip() for a in seed_apps if a and str(a).strip()]

	while queue:
		app = queue.pop(0)
		if app in seen:
			continue
		seen.add(app)
		order.append(app)
		if app in {"frappe", "erpnext", "payments"}:
			continue
		if not _app_source_present(app):
			continue
		try:
			hooks = frappe.get_hooks(app_name=app)
		except Exception:
			continue
		for raw in hooks.get("required_apps") or ():
			if not isinstance(raw, str):
				continue
			dep = raw.strip()
			if dep and dep not in seen:
				queue.append(dep)

	return order


def ensure_hook_dependency_apps_registered(seed_apps: Iterable[str]) -> None:
	"""Append local dependency app folders to ``sites/apps.txt`` before ``install_app`` runs.

	Idempotent: skips slugs already present. Refreshes bench module map afterward.
	"""
	bench_path = Path(get_bench_path())
	apps_txt = bench_path / "sites" / "apps.txt"
	apps_dir = bench_path / "apps"
	if not apps_txt.exists() or not apps_dir.exists():
		return

	seeds = list(dict.fromkeys([s for s in seed_apps if s]))
	if not seeds:
		return

	walk_order = _walk_required_app_dependency_slugs(seeds)
	raw_text = apps_txt.read_text(encoding="utf-8")
	lines = raw_text.splitlines()
	current_lines = _repair_apps_txt_entries(lines)
	current_set = set(current_lines)

	to_add: list[str] = []
	for app in walk_order:
		if app in {"frappe", "erpnext", "payments"}:
			continue
		if app in current_set:
			continue
		if (apps_dir / app).is_dir():
			to_add.append(app)
			current_set.add(app)

	if not to_add:
		return

	with apps_txt.open("a", encoding="utf-8") as f:
		if apps_txt.stat().st_size > 0:
			with apps_txt.open("rb") as r:
				r.seek(-1, 2)
				if r.read(1) != b"\n":
					f.write("\n")
		for app in to_add:
			f.write(f"{app}\n")

	try:
		frappe.cache.delete_value("app_modules")
	except Exception:
		pass
	frappe.setup_module_map(include_all_apps=True)


def ensure_local_bench_app_dirs_in_apps_txt() -> None:
	"""Append any ``apps/<slug>`` folder that looks like a Frappe app but is missing from ``sites/apps.txt``.

	``install_app`` resolves ``required_apps`` via ``parse_app_name``. Custom slugs that are not in
	``apps.txt`` fall through to GitHub tag parsing; ``find_org`` only knows frappe/erpnext and raises
	``InvalidRemoteException``. Cloning repos without updating ``apps.txt`` therefore breaks migrate.
	"""
	bench_path = Path(get_bench_path())
	apps_txt = bench_path / "sites" / "apps.txt"
	apps_dir = bench_path / "apps"
	if not apps_txt.exists() or not apps_dir.is_dir():
		return

	raw_text = apps_txt.read_text(encoding="utf-8")
	lines = raw_text.splitlines()
	current = _repair_apps_txt_entries(lines)
	current_set = set(current)

	to_add: list[str] = []
	for p in sorted(apps_dir.iterdir(), key=lambda x: x.name.lower()):
		if not p.is_dir() or p.name.startswith("."):
			continue
		name = p.name
		if name in current_set:
			continue
		if not _app_source_present(name):
			continue
		to_add.append(name)
		current_set.add(name)

	if not to_add:
		return

	with apps_txt.open("a", encoding="utf-8") as f:
		if apps_txt.stat().st_size > 0:
			with apps_txt.open("rb") as r:
				r.seek(-1, 2)
				if r.read(1) != b"\n":
					f.write("\n")
		for app in to_add:
			f.write(f"{app}\n")

	try:
		frappe.cache.delete_value("app_modules")
	except Exception:
		pass
	frappe.setup_module_map(include_all_apps=True)


def ensure_global_defaults_compat():
	"""Provide Global Defaults compatibility on sites where this DocType is absent.

	Some custom modules still read `Global Defaults.default_company/default_currency`.
	On environments where this DocType is not present, setup wizard can show
	"DocType Global Defaults not found". This creates a lightweight Single DocType
	once, then seeds basic values from Company if available.
	"""
	if frappe.db.exists("DocType", "Global Defaults"):
		return

	# On pure-Frappe sites (no ERPNext), DocTypes like Company/Currency might not exist.
	# Use Data fields in that case to avoid invalid Link options during DocType validation.
	company_exists = frappe.db.exists("DocType", "Company")
	currency_exists = frappe.db.exists("DocType", "Currency")

	doc = frappe.get_doc(
		{
			"doctype": "DocType",
			"name": "Global Defaults",
			"module": "Omnexa Core",
			"custom": 1,
			"issingle": 1,
			"istable": 0,
			"editable_grid": 0,
			"fields": [
				{
					"fieldname": "default_company",
					"label": "Default Company",
					"fieldtype": "Link" if company_exists else "Data",
					"options": "Company" if company_exists else ""
	},
				{
					"fieldname": "default_currency",
					"label": "Default Currency",
					"fieldtype": "Link" if currency_exists else "Data",
					"options": "Currency" if currency_exists else ""
	},
			],
			"permissions": [
				{
					"role": "System Manager",
					"read": 1,
					"write": 1,
					"create": 1,
					"delete": 1
	}
			]}
	)
	doc.insert(ignore_permissions=True)

	if not company_exists:
		frappe.clear_cache()
		return

	company = frappe.db.get_value("Company", {}, "name")
	if company:
		frappe.db.set_single_value("Global Defaults", "default_company", company)
		currency = frappe.db.get_value("Company", company, "default_currency")
		if currency:
			frappe.db.set_single_value("Global Defaults", "default_currency", currency)

	frappe.clear_cache()


def ensure_project_contract_link_compat():
	"""Fallback Link->Data when `Project Contract` DocType is unavailable.

	Several PM doctypes use `project` Link fields targeting `Project Contract`.
	On stacks where this DocType is not present, Frappe raises:
	`Field project is referring to non-existing doctype Project Contract`.
	To keep installs/migrations stable, downgrade these links to Data until
	the target DocType is available.
	"""
	if frappe.db.exists("DocType", "Project Contract"):
		return

	patched = 0

	docfields = frappe.get_all(
		"DocField",
		filters={"fieldtype": "Link", "options": "Project Contract"
	},
		fields=["name", "parent", "fieldname"],
		limit_page_length=500,
	)
	for row in docfields:
		frappe.db.set_value(
			"DocField",
			row["name"],
			{"fieldtype": "Data", "options": ""
	},
			update_modified=False,
		)
		patched += 1

	custom_fields = frappe.get_all(
		"Custom Field",
		filters={"fieldtype": "Link", "options": "Project Contract"
	},
		fields=["name", "dt", "fieldname"],
		limit_page_length=500,
	)
	for row in custom_fields:
		frappe.db.set_value(
			"Custom Field",
			row["name"],
			{"fieldtype": "Data", "options": ""
	},
			update_modified=False,
		)
		patched += 1

	if patched:
		frappe.clear_cache()


def install_required_site_apps():
	"""Install required apps once omnexa_core is installed on a site.

	Important: This runs after omnexa_core install to avoid circular required_apps recursion.
	Frappe installer already skips apps that are already installed.
	"""
	target_apps = _target_site_apps()
	ensure_local_bench_app_dirs_in_apps_txt()
	target_apps = _target_site_apps()
	strict_required_apps = _strict_required_site_apps()
	available = set(frappe.get_all_apps())
	installed = set(frappe.get_installed_apps())
	missing_on_disk_required = [app for app in strict_required_apps if not _app_source_present(app)]

	missing_sources_required = [app for app in strict_required_apps if app not in available or app in missing_on_disk_required]
	# Also fetch when optional stack apps (apps.txt / org discovery) are missing on disk —
	# otherwise we only ran ``ensure_required_apps_fetched`` in ``before_migrate`` and could skip
	# re-fetch here if the mandatory set was already satisfied.
	needs_fetch = missing_sources_required or any(not _app_source_present(a) for a in target_apps)
	if needs_fetch:
		ensure_required_apps_fetched()
		ensure_local_bench_app_dirs_in_apps_txt()
		target_apps = _target_site_apps()
		ensure_required_apps_are_registered()
		available = set(frappe.get_all_apps())
		missing_on_disk_required = [app for app in strict_required_apps if not _app_source_present(app)]
		missing_sources_required = [app for app in strict_required_apps if app not in available or app in missing_on_disk_required]
	_ensure_required_apps_importable()
	if missing_sources_required:
		frappe.throw(
			"Required apps are missing from bench sources/apps.txt (mandatory core set): "
			+ ", ".join(missing_sources_required)
			+ ". Run `bench get-app` for them (or set OMNEXA_AUTO_GET_APPS=1 and ensure `bench` is on PATH), "
			"then install omnexa_core again."
		)

	# Allow operators to keep fetch-only mode when needed.
	if not _auto_install_site_apps_enabled():
		frappe.msgprint(
			_(
				"Omnexa Core fetched and registered stack apps only. "
				"Auto-install is disabled (set OMNEXA_AUTO_INSTALL_SITE_APPS=1 to enable)."
			),
			indicator="blue",
			alert=True,
		)
		return

	bootstrap_seed_apps = (
		target_apps if _auto_install_full_stack_on_core_enabled() else strict_required_apps
	)
	install_candidates = [app for app in bootstrap_seed_apps if app in available and _app_source_present(app)]
	# If a dependency exists under ``apps/`` but is missing from ``sites/apps.txt``,
	# ``install_app`` prerequisite resolution calls ``parse_app_name`` and errors with
	# ``InvalidRemoteException`` (GitHub tag parsing fallback).
	seed_for_hook_deps = [a for a in bootstrap_seed_apps if _app_source_present(a)]
	ensure_hook_dependency_apps_registered(seed_for_hook_deps)
	available = set(frappe.get_all_apps())
	install_candidates = [app for app in bootstrap_seed_apps if app in available and _app_source_present(app)]
	_ensure_required_apps_importable()
	frappe.flags.omnexa_stack_installed_new_apps = False
	frappe.flags.omnexa_suppress_after_app_workspace_sync = True
	try:
		with _tolerate_missing_eng_stub_required_apps():
			for app in install_candidates:
				if app in installed:
					continue
				try:
					install_site_app(app, verbose=False, set_as_patched=True, force=False)
					frappe.flags.omnexa_stack_installed_new_apps = True
				except Exception:
					# Keep omnexa_core bootstrap resilient; apps with business prerequisites
					# (e.g. requiring Company) can be installed later after setup wizard.
					frappe.log_error(
						frappe.get_traceback(),
						f"Omnexa: deferred install for app `{app}` during core bootstrap",
					)
	finally:
		frappe.flags.omnexa_suppress_after_app_workspace_sync = False


def ensure_setup_wizard_prerequisites():
	"""Guarantee wizard dependencies exist before creating masters.

	`setup_wizard_create_core_masters` writes GL Account records, which require
	`omnexa_accounting` to be installed on the site first.
	"""
	ensure_required_apps_fetched()
	ensure_required_apps_are_registered()
	ensure_local_bench_app_dirs_in_apps_txt()
	if "omnexa_accounting" in set(frappe.get_installed_apps()):
		return
	if not _app_source_present("omnexa_accounting"):
		frappe.throw(
			"omnexa_accounting source is missing from bench. "
			"Please run `bench get-app https://github.com/ErpGenex/omnexa_accounting.git --branch develop`."
		)
	install_site_app("omnexa_accounting", verbose=False, set_as_patched=True, force=False)


def _missing_source_apps() -> list[str]:
	available = set(frappe.get_all_apps())
	return [app for app in _strict_required_site_apps() if app not in available or not _app_source_present(app)]


def _install_missing_required_apps() -> tuple[list[str], list[str], list[str]]:
	"""Install every target app not yet on the site.

	Returns ``(installed_now, already_skipped, deferred)``. Apps whose ``before_install`` or install
	raises (e.g. ``omnexa_nursery`` requiring a Company) are logged and listed in ``deferred`` so
	``sync_stack`` can complete; re-run after setup wizard / Company creation.
	"""
	ensure_local_bench_app_dirs_in_apps_txt()
	target_apps = [app for app in _target_site_apps() if _app_source_present(app)]
	installed = set(frappe.get_installed_apps())
	installed_now = []
	skipped = []
	deferred: list[str] = []
	seed_for_hook_deps = [a for a in _target_site_apps() if _app_source_present(a)]
	ensure_hook_dependency_apps_registered(seed_for_hook_deps)
	frappe.flags.omnexa_suppress_after_app_workspace_sync = True
	try:
		with _tolerate_missing_eng_stub_required_apps():
			for app in target_apps:
				if app in installed:
					skipped.append(app)
					continue
				try:
					install_site_app(app, verbose=False, set_as_patched=True, force=False)
					installed_now.append(app)
					installed.add(app)
				except Exception:
					frappe.log_error(
						frappe.get_traceback(),
						f"Omnexa: deferred install for app `{app}` during sync_stack",
					)
					deferred.append(app)
	finally:
		frappe.flags.omnexa_suppress_after_app_workspace_sync = False
	return installed_now, skipped, deferred


@frappe.whitelist()
def sync_stack(run_migrate=1, skip_search_index=1):
	"""Install every app listed in ``sites/apps.txt`` that is not yet on the site (plus mandatory set).

	Use when ``bench install-app omnexa_core`` reports "already installed" but vertical apps are missing:
	``bench --site <site> execute omnexa_core.install.sync_stack``

	Also runs migrate by default so DocTypes from newly installed apps sync.

	Returns a dict including ``deferred_install``: apps skipped due to prerequisites (e.g. Company
	required by ``omnexa_nursery``) — complete setup then run ``sync_stack`` again.

	Usage:
	bench --site <site> execute omnexa_core.install.sync_stack
	bench --site <site> execute omnexa_core.install.sync_stack --kwargs "{'run_migrate': 0}"
	"""
	enforce_supported_frappe_version()
	ensure_required_apps_fetched()
	ensure_required_apps_are_registered()

	missing_sources = _missing_source_apps()
	if missing_sources:
		frappe.throw(
			"Required apps are missing from bench (apps.txt): "
			+ ", ".join(missing_sources)
			+ ". Run `bench get-app` for them or enable auto-fetch (OMNEXA_AUTO_GET_APPS=1, `bench` on PATH)."
		)

	installed_now, skipped, deferred = _install_missing_required_apps()
	result = {
		"installed_now": installed_now,
		"already_installed": skipped,
		"deferred_install": deferred,
		"migrated": False
	}

	if cint(run_migrate):
		from frappe.migrate import SiteMigration

		site_name = frappe.local.site
		SiteMigration(skip_search_index=bool(cint(skip_search_index))).run(site=site_name)
		result["migrated"] = True
		_reinit_frappe_site_after_site_migration(site_name)

	# Migrate before desk rebuild so Number Cards / charts / DocTypes from new apps exist.
	run_site_hardening_after_app_changes()

	if _auto_bench_build_after_core_bootstrap_enabled() and installed_now:
		_maybe_run_bench_build_best_effort()

	return result


@frappe.whitelist()
def export_bench_app_git_heads():
	"""Return ``{app: {"head": "<sha>", "dirty": bool}
	}`` from each ``apps/<app>`` git checkout.

	Run on the **local** bench and on the **remote** bench; the ``head`` values must match for true
	code parity with your machine. After aligning repos, run ``run_workspace_desk_sync`` on the site
	for desk/KPI parity (that is DB state, not git)."""
	app_root = Path(get_bench_path()) / "apps"
	out: dict[str, dict[str, Any]] = {}
	for app in sorted(frappe.get_all_apps()):
		adir = app_root / app
		if not adir.is_dir():
			out[app] = {"head": None, "note": "missing_on_disk"
	}
			continue
		if not (adir / ".git").exists():
			out[app] = {"head": None, "note": "not_git"
	}
			continue
		try:
			head = subprocess.run(
				["git", "-C", str(adir), "rev-parse", "HEAD"],
				capture_output=True,
				text=True,
				timeout=45,
				check=True,
			).stdout.strip()
			porcelain = subprocess.run(
				["git", "-C", str(adir), "status", "--porcelain"],
				capture_output=True,
				text=True,
				timeout=45,
				check=True,
			).stdout.strip()
			out[app] = {"head": head, "dirty": bool(porcelain)
	}
		except Exception as e:
			out[app] = {"head": None, "error": str(e)
	}
	return out


@frappe.whitelist()
def debug_workspace_payload(workspace_name="Trading"):
	"""Diagnostics: inspect workspace payload as served by Desk API."""
	frappe.has_permission("Workspace", "read", throw=True)
	from frappe.desk.desktop import get_desktop_page

	ws = frappe.get_doc("Workspace", workspace_name)
	payload = get_desktop_page(dumps({"name": ws.name, "title": ws.title, "public": ws.public
	}))
	charts = ((payload or {}).get("charts") or {}).get("items") or []
	number_cards = ((payload or {}).get("number_cards") or {}).get("items") or []
	shortcuts = ((payload or {}).get("shortcuts") or {}).get("items") or []
	return {
		"workspace": workspace_name,
		"charts_count": len(charts),
		"chart_names": [c.get("chart_name") for c in charts],
		"number_cards_count": len(number_cards),
		"shortcuts_count": len(shortcuts)
	}


@frappe.whitelist()
def force_repair_workspace_charts():
	frappe.only_for("System Manager")
	"""Force-repair Workspace Chart rows from workspace content blocks.

	This bypasses full Workspace save/validation (which may fail on unrelated broken links)
	and keeps chart rows aligned with chart blocks so Desk chart widgets always resolve.
	"""
	workspaces = frappe.get_all("Workspace", fields=["name", "content"])
	patched = 0
	inserted = 0
	missing_dashboard_charts = []

	for ws in workspaces:
		content = ws.get("content") or "[]"
		try:
			blocks = loads(content)
		except Exception:
			blocks = []

		chart_names = []
		for b in blocks:
			if (b or {}).get("type") != "chart":
				continue
			chart_name = ((b or {}).get("data") or {}).get("chart_name")
			if chart_name and chart_name not in chart_names:
				chart_names.append(chart_name)

		if not chart_names:
			continue

		# Keep label identical to chart_name so workspace chart block lookup succeeds.
		frappe.db.sql(
			"""
			UPDATE `tabWorkspace Chart`
			SET label = chart_name
			WHERE parent = %s
			""",
			(ws["name"],),
		)

		existing_rows = frappe.db.sql(
			"""
			SELECT chart_name
			FROM `tabWorkspace Chart`
			WHERE parent = %s
			""",
			(ws["name"],),
			as_list=True,
		)
		existing = {row[0] for row in existing_rows if row and row[0]}

		next_idx = cint(
			frappe.db.sql(
				"SELECT COALESCE(MAX(idx), 0) FROM `tabWorkspace Chart` WHERE parent = %s",
				(ws["name"],),
			)[0][0]
		)

		for chart_name in chart_names:
			if not frappe.db.exists("Dashboard Chart", chart_name):
				missing_dashboard_charts.append({"workspace": ws["name"], "chart_name": chart_name
	})
				continue
			if chart_name in existing:
				continue

			next_idx += 1
			inserted += 1
			frappe.db.sql(
				"""
				INSERT INTO `tabWorkspace Chart`
					(name, creation, modified, modified_by, owner, docstatus, idx, parent, parentfield, parenttype, chart_name, label)
				VALUES
					(%s, NOW(), NOW(), %s, %s, 0, %s, %s, 'charts', 'Workspace', %s, %s)
				""",
				(
					frappe.generate_hash(length=10),
					frappe.session.user,
					frappe.session.user,
					next_idx,
					ws["name"],
					chart_name,
					chart_name,
				),
			)
		patched += 1

	frappe.db.commit()
	return {
		"patched_workspaces": patched,
		"inserted_rows": inserted,
		"missing_dashboard_charts": missing_dashboard_charts[:100],
		"missing_dashboard_charts_count": len(missing_dashboard_charts)
	}


@frappe.whitelist()
def force_seed_workspace_charts(workspace_name="Fixed Assets", limit=4):
	"""Seed charts for one workspace when chart blocks/rows are missing."""
	frappe.has_permission("Workspace", "write", throw=True)
	limit = max(1, min(cint(limit), 8))
	if not frappe.db.exists("Workspace", workspace_name):
		return {"workspace": workspace_name, "seeded": 0, "reason": "workspace_not_found"
	}

	ws = frappe.get_doc("Workspace", workspace_name)
	module = ws.module or ""
	title = ws.title or ws.name

	# Pick aggregatable doctypes from same module.
	dts = frappe.get_all(
		"DocType",
		fields=["name"],
		filters={"module": module, "issingle": 0, "is_virtual": 0
	},
		order_by="modified desc",
		limit_page_length=40,
	)
	doctypes = [d["name"] for d in dts if d.get("name")]
	if not doctypes:
		return {"workspace": workspace_name, "seeded": 0, "reason": "no_doctypes"
	}

	charts = []
	for dt in doctypes:
		if len(charts) >= limit:
			break
		chart_name = f"{title} · {dt[:28]} Trend"
		if not frappe.db.exists("Dashboard Chart", chart_name):
			doc = frappe.get_doc(
				{
					"doctype": "Dashboard Chart",
					"chart_name": chart_name,
					"module": None,
					"is_public": 1,
					"chart_type": "Count",
					"document_type": dt,
					"based_on": "creation",
					"timeseries": 1,
					"timespan": "Last Month",
					"time_interval": "Daily",
					"type": "Line",
					"filters_json": "[]"
	}
			)
			doc.insert(ignore_permissions=True)
		charts.append(chart_name)

	# Rebuild workspace chart child rows.
	ws.charts = []
	for ch in charts:
		ws.append("charts", {"chart_name": ch, "label": ch
	})

	# Ensure chart blocks exist in content.
	try:
		blocks = loads(ws.content or "[]")
		if not isinstance(blocks, list):
			blocks = []
	except Exception:
		blocks = []

	blocks = [b for b in blocks if (b or {}).get("type") != "chart"]
	header_idx = None
	for i, b in enumerate(blocks):
		if (b or {}).get("type") == "header":
			text = (((b or {}).get("data") or {
	}).get("text") or "").lower()
			if "charts" in text:
				header_idx = i
				break

	new_chart_blocks = []
	for i, ch in enumerate(charts):
		new_chart_blocks.append(
			{"id": f"seed-ch-{i
	}", "type": "chart", "data": {"chart_name": ch, "col": 4}
	}
		)

	if header_idx is None:
		blocks.append({"id": "seed-ch-h", "type": "header", "data": {"text": "<span class=\"h5\"><b>Charts</b></span>", "col": 12}
	})
		blocks.extend(new_chart_blocks)
	else:
		blocks[header_idx + 1 : header_idx + 1] = new_chart_blocks

	ws.content = dumps(blocks)
	ws.save(ignore_permissions=True)
	frappe.db.commit()

	return {"workspace": workspace_name, "seeded": len(charts), "chart_names": charts
	}




def remove_legacy_people_workspace():
	"""Single HR desk: drop duplicate Omnexa Core workspace `People` (use `/app/hr`)."""
	if not frappe.db.exists("Workspace", "People"):
		return
	try:
		frappe.delete_doc("Workspace", "People", force=1, ignore_permissions=True)
		frappe.db.commit()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: remove_legacy_people_workspace")


def remove_legacy_finance_workspace():
	"""Single finance desk: `Finance` duplicated links already on Accounting (`/app/accounting`)."""
	if not frappe.db.exists("Workspace", "Finance"):
		return
	try:
		frappe.delete_doc("Workspace", "Finance", force=1, ignore_permissions=True)
		frappe.db.commit()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: remove_legacy_finance_workspace")


def remove_legacy_finance_group_stub_workspaces():
	"""Remove Omnexa Core stub workspaces that duplicated real finance apps under Finance Group."""
	for name in (
		"ALM Workspace",
		"Credit Risk Workspace",
		"Credit Engine Workspace",
		"Consumer Finance Workspace",
	):
		if not frappe.db.exists("Workspace", name):
			continue
		try:
			frappe.delete_doc("Workspace", name, force=1, ignore_permissions=True)
		except Exception:
			frappe.log_error(frappe.get_traceback(), f"Omnexa: remove_legacy_finance_group_stub {name}")
	frappe.db.commit()


FINANCE_BASELINE_ROLES = (
	"Finance",
	"Finance Group Executive",
	"Finance Accounting Controller",
	"Finance Asset Controller",
	"Finance Manager",
	"Finance Manager (Insurance)",
	"Finance Auto Officer",
	"Finance Consumer Officer",
	"Finance Credit Officer",
	"Finance Factoring Officer",
	"Finance GRC Officer",
	"Finance Leasing Officer",
	"Finance Microfinance Officer",
	"Finance Mortgage Officer",
	"Finance Risk Analyst",
	"Finance SME Officer",
	"Finance Treasury Officer",
)


def ensure_omnexa_roles():
	"""Create baseline roles referenced by Omnexa Core DocTypes (see Docs/specs)."""
	for role_name in ("Company Admin", "Tax Integration", *FINANCE_BASELINE_ROLES):
		if frappe.db.exists("Role", role_name):
			continue
		doc = frappe.new_doc("Role")
		doc.role_name = role_name
		doc.desk_access = 1
		doc.is_custom = 1
		doc.insert(ignore_permissions=True)


def apply_default_branding():
	"""Set desk/login logo to the canonical `logo.svg` shipped with omnexa_core.

	We store it as a public File so it works consistently on any new server.
	"""
	bench_path = Path(get_bench_path())

	# Preferred source: packaged file inside omnexa_core.
	app_logo_svg_path = Path(__file__).resolve().parent / "public" / "images" / "logo.svg"
	logo_file_name = "logo.svg"
	logo_file_url = f"/files/{logo_file_name}"

	# Legacy fallback (previous requirement).
	legacy_png_path = bench_path / "Docs" / "OLDDOC" / "docs" / "Docs" / "logo" / "logo.png"
	legacy_png_file_name = "erpgenex-logo.png"
	legacy_png_file_url = f"/files/{legacy_png_file_name}"

	target_logo_url = ""
	try:
		# 1) Canonical logo.svg from inside the app (preferred).
		if app_logo_svg_path.exists():
			# Replace stale File record so content updates.
			for old_file in frappe.get_all("File", filters={"file_url": logo_file_url
	}, pluck="name"):
				try:
					frappe.delete_doc("File", old_file, force=1, ignore_permissions=True)
				except Exception:
					pass

			save_file(
				logo_file_name,
				app_logo_svg_path.read_bytes(),
				"Navbar Settings",
				"Navbar Settings",
				is_private=0,
			)
			target_logo_url = logo_file_url

		# 2) Optional compatibility: older setups where logo.svg existed in bench root.
		else:
			bench_logo_svg_path = bench_path / "Docs" / "logo.svg"
			if bench_logo_svg_path.exists():
				for old_file in frappe.get_all("File", filters={"file_url": logo_file_url
	}, pluck="name"):
					try:
						frappe.delete_doc("File", old_file, force=1, ignore_permissions=True)
					except Exception:
						pass

				save_file(
					logo_file_name,
					bench_logo_svg_path.read_bytes(),
					"Navbar Settings",
					"Navbar Settings",
					is_private=0,
				)
				target_logo_url = logo_file_url

			# 3) Legacy PNG fallback (previous requirement).
			elif legacy_png_path.exists():
				for old_file in frappe.get_all("File", filters={"file_url": legacy_png_file_url
	}, pluck="name"):
					try:
						frappe.delete_doc("File", old_file, force=1, ignore_permissions=True)
					except Exception:
						pass

				save_file(
					legacy_png_file_name,
					legacy_png_path.read_bytes(),
					"Navbar Settings",
					"Navbar Settings",
					is_private=0,
				)
				target_logo_url = legacy_png_file_url

			# 4) Last resort: app-bundled placeholder.
			else:
				target_logo_url = "/assets/omnexa_core/images/erpgenex-logo.svg"
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: set navbar app_logo")
		# save_file() can fail when site_path is relative in hook context
		# (FileNotFoundError on ./<site>/public/files). The packaged asset
		# always exists — use the real brand logo instead of leaving
		# app_logo empty (empty falls back to the tiny placeholder).
		if app_logo_svg_path.exists():
			target_logo_url = "/assets/omnexa_core/images/logo.svg"

	try:
		frappe.db.set_single_value("Navbar Settings", "app_logo", target_logo_url)
		# Login page uses Website Settings.app_logo with higher priority than Navbar Settings.
		# Keep them in sync so /login shows the same logo everywhere. Guard the
		# DocType check — has_column() raises TableMissingError when the doctype
		# is absent (e.g. website module not synced on this site).
		if frappe.db.exists("DocType", "Website Settings") and frappe.get_meta("Website Settings").has_field("app_logo"):
			frappe.db.set_single_value("Website Settings", "app_logo", target_logo_url, update_modified=False)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: set navbar app_logo")


def setup_wizard_create_core_masters(args):
	"""Create company, head branch, tax baseline, and starter CoA from setup wizard."""
	ensure_setup_wizard_prerequisites()
	if not isinstance(args, dict):
		args = {}

	company_name = (args.get("omnexa_company_name") or args.get("company_name") or "").strip()
	company_abbr = (args.get("omnexa_company_abbr") or args.get("company_abbr") or "").strip().upper()
	branch_name = (args.get("omnexa_main_branch_name") or "").strip()
	branch_code = (args.get("omnexa_main_branch_code") or "").strip().upper()
	tax_id = (args.get("omnexa_tax_id") or "").strip()
	branch_tax_id = (args.get("omnexa_branch_tax_id") or tax_id).strip()
	business_activity = (args.get("omnexa_business_activity") or "").strip()
	industry_sector = (args.get("omnexa_industry_sector") or "").strip()
	numbering_mode = (args.get("omnexa_account_numbering_mode") or "").strip()
	default_vat_rate = flt(args.get("omnexa_default_vat_rate") or 0)
	enable_starter_coa = cint(args.get("omnexa_enable_starter_coa") or 0)
	seed_demo_data = cint(args.get("omnexa_seed_demo_data") or 0)

	# Keep setup wizard resilient even if user skips the custom slide.
	if not company_name:
		company_name = "My Company"
	if not company_abbr:
		company_abbr = "".join(ch for ch in company_name if ch.isalnum())[:4].upper() or "COMP"
	if not branch_name:
		branch_name = "Main Branch"
	if not branch_code:
		branch_code = "HO"

	currency = (args.get("currency") or "USD").strip() or "USD"
	country = (args.get("omnexa_country") or args.get("country") or "Egypt").strip() or "Egypt"
	use_advanced_numbering = numbering_mode.lower().startswith("advanced")

	# Ensure Custom Field rows exist and tables are altered before first Company/Branch INSERT
	# (avoids Unknown column 'supporting_attachment' if install hooks ran out of order).
	ensure_company_branding_fields()
	ensure_global_supporting_attachment_fields()

	company = _ensure_company(company_name, company_abbr, currency, country, tax_id)
	_apply_company_profile_fields(company, business_activity, industry_sector)
	branch = _ensure_branch(company, branch_name, branch_code, branch_tax_id)
	_ensure_tax_accounts(company, company_abbr, branch_code, default_vat_rate, use_advanced_numbering)
	_set_default_company_branch(company=company, branch=branch, args=args)
	if enable_starter_coa:
		_ensure_starter_chart_of_accounts(
			company=company,
			branch=branch,
			activity=business_activity or industry_sector or "General",
			use_advanced_numbering=use_advanced_numbering,
		)
	if seed_demo_data:
		_seed_demo_data(company=company, branch=branch, activity=business_activity or industry_sector)
	_grant_full_access_to_setup_user(args)


def _apply_company_profile_fields(company: str, business_activity: str, industry_sector: str) -> None:
	if not company:
		return
	try:
		if business_activity:
			if frappe.db.has_column("Company", "business_activity"):
				frappe.db.set_value("Company", company, "business_activity", business_activity, update_modified=False)
			elif frappe.db.has_column("Company", "custom_business_activity"):
				frappe.db.set_value(
					"Company",
					company,
					"custom_business_activity",
					business_activity,
					update_modified=False,
				)
		if industry_sector:
			if frappe.db.has_column("Company", "industry_sector"):
				frappe.db.set_value("Company", company, "industry_sector", industry_sector, update_modified=False)
			elif frappe.db.has_column("Company", "industry"):
				frappe.db.set_value("Company", company, "industry", industry_sector, update_modified=False)
			elif frappe.db.has_column("Company", "custom_industry_sector"):
				frappe.db.set_value(
					"Company",
					company,
					"custom_industry_sector",
					industry_sector,
					update_modified=False,
				)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: apply company profile fields")


def _seed_demo_data(company: str, branch: str, activity: str) -> None:
	try:
		if "omnexa_accounting" not in set(frappe.get_installed_apps()):
			return
		from omnexa_accounting.utils.production_readiness import seed_activity_demo_data
		from omnexa_accounting.utils.demo_workspace_seed import ensure_demo_workspace_seed

		# Seed masters + a small transaction chain, then run the full aligned demo horizon
		# so cross-module reports (sell/buy/stock/accounting) are not empty by default.
		seed_activity_demo_data(
			company=company,
			branch=branch,
			activity=activity or "General",
			include_transactions=1,
		)
		ensure_demo_workspace_seed(company=company, branch=branch, forced=True)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: setup wizard demo data seed")


def _grant_full_access_to_setup_user(args: dict) -> None:
	"""Grant broad access to the first setup user as requested by project policy."""
	try:
		email = (args.get("email") or "").strip()
		if not email or not frappe.db.exists("User", email):
			return

		user_doc = frappe.get_doc("User", email)
		user_doc.user_type = "System User"
		user_doc.enabled = 1

		# Keep safe exclusions; "Guest"/"All" are not assignable business roles.
		excluded_roles = {"Guest", "All"}
		all_roles = [
			r.name
			for r in frappe.get_all("Role", fields=["name"])
			if r.name not in excluded_roles
		]

		existing = {row.role for row in (user_doc.roles or []) if row.role}
		for role_name in all_roles:
			if role_name in existing:
				continue
			user_doc.append("roles", {"role": role_name
	})

		user_doc.flags.ignore_permissions = True
		user_doc.save(ignore_permissions=True)

		# Prefer head-office context for first login.
		company = frappe.db.get_single_value("Global Defaults", "default_company") if frappe.db.exists("DocType", "Global Defaults") else None
		if company:
			head_branch = frappe.db.get_value("Branch", {"company": company, "is_head_office": 1
	}, "name")
			if head_branch:
				frappe.db.set_default("Branch", head_branch, parent=email)
			frappe.db.set_default("Company", company, parent=email)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: grant full access to setup user")


def _set_default_company_branch(company: str, branch: str, args: dict) -> None:
	"""Ensure system defaults and the setup user start from head-office branch context."""
	try:
		if company:
			frappe.db.set_default("Company", company)
		if branch:
			frappe.db.set_default("Branch", branch)
		email = (args.get("email") or "").strip()
		if email and frappe.db.exists("User", email):
			if company:
				frappe.db.set_default("Company", company, parent=email)
			if branch:
				frappe.db.set_default("Branch", branch, parent=email)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: set default company/branch")


def _sync_doctype_database_schema(doctype: str) -> None:
	"""Align MySQL columns with DocType meta (custom fields e.g. supporting_attachment).

	Setup wizard can run when Custom Field rows exist but ``updatedb`` was skipped on an edge install path.
	"""
	if not frappe.db.exists("DocType", doctype):
		return
	try:
		frappe.db.updatedb(doctype)
		frappe.clear_cache(doctype=doctype)
	except Exception:
		frappe.log_error(frappe.get_traceback(), f"Omnexa: updatedb {doctype} (schema sync)")


def _ensure_company(company_name, company_abbr, currency, country, tax_id):
	existing = frappe.db.get_value("Company", {"abbr": company_abbr
	}, "name")
	if existing:
		return existing

	_sync_doctype_database_schema("Company")

	doc = frappe.get_doc(
		{
			"doctype": "Company",
			"company_name": company_name,
			"abbr": company_abbr,
			"status": "Active",
			"default_currency": currency,
			"country": country,
			"tax_id": tax_id
	}
	)
	doc.insert(ignore_permissions=True)
	return doc.name


def _ensure_branch(company, branch_name, branch_code, tax_id):
	# Setup Wizard may already create a head-office branch before omnexa_core hook runs.
	# Reuse it to avoid: "Only one head office branch is allowed per company."
	existing_head_office = frappe.db.get_value("Branch", {"company": company, "is_head_office": 1
	}, "name")
	if existing_head_office:
		if tax_id and frappe.db.has_column("Branch", "tax_id"):
			current_tax_id = frappe.db.get_value("Branch", existing_head_office, "tax_id")
			if not current_tax_id:
				frappe.db.set_value("Branch", existing_head_office, "tax_id", tax_id, update_modified=False)
		return existing_head_office

	existing_same_code = frappe.db.get_value("Branch", {"company": company, "branch_code": branch_code
	}, "name")
	if existing_same_code:
		frappe.db.set_value("Branch", existing_same_code, "is_head_office", 1, update_modified=False)
		if tax_id and frappe.db.has_column("Branch", "tax_id"):
			current_tax_id = frappe.db.get_value("Branch", existing_same_code, "tax_id")
			if not current_tax_id:
				frappe.db.set_value("Branch", existing_same_code, "tax_id", tax_id, update_modified=False)
		return existing_same_code

	_sync_doctype_database_schema("Branch")

	doc = frappe.get_doc(
		{
			"doctype": "Branch",
			"branch_name": branch_name,
			"branch_code": branch_code,
			"status": "Active",
			"company": company,
			"is_head_office": 1
	}
	)
	doc.insert(ignore_permissions=True)
	if tax_id and frappe.db.has_column("Branch", "tax_id"):
		frappe.db.set_value("Branch", doc.name, "tax_id", tax_id, update_modified=False)
	return doc.name


def _normalize_code(value: str | None, length: int = 2, fallback: str = "XX") -> str:
	s = "".join(ch for ch in (value or "").upper() if ch.isalnum())
	if len(s) >= length:
		return s[:length]
	return (s + fallback)[:length]


def _account_type_code(account_type: str | None) -> str:
	return {
		"Asset": "AS",
		"Liability": "LI",
		"Equity": "EQ",
		"Income": "IN",
		"Expense": "EX"
	}.get(account_type or "", "OT")


def _compose_account_number(
	company_abbr: str,
	branch_code: str,
	account_type: str,
	subtype_code: str,
	main_no: str,
	child_no: str,
) -> str:
	# Format requested:
	# Company(2)-Branch(2)-AccountType(2)-SubType(2)-Main(4)-Child(2)
	co = _normalize_code(company_abbr, 2, "CO")
	br = _normalize_code(branch_code, 2, "BR")
	ty = _account_type_code(account_type)
	st = _normalize_code(subtype_code, 2, "GN")
	main = "".join(ch for ch in str(main_no) if ch.isdigit()).zfill(4)[-4:]
	child = "".join(ch for ch in str(child_no) if ch.isdigit()).zfill(2)[-2:]
	return f"{co}-{br}-{ty}-{st}-{main}-{child}"


def _account_no(
	company_abbr: str,
	branch_code: str,
	account_type: str,
	subtype_code: str,
	main_no: str,
	child_no: str,
	use_advanced_numbering: bool,
) -> str:
	if use_advanced_numbering:
		return _compose_account_number(company_abbr, branch_code, account_type, subtype_code, main_no, child_no)
	main = "".join(ch for ch in str(main_no) if ch.isdigit()).zfill(4)[-4:]
	child = "".join(ch for ch in str(child_no) if ch.isdigit()).zfill(2)[-2:]
	return f"{main}{child}"


def _ensure_tax_accounts(company, company_abbr, branch_code, default_vat_rate, use_advanced_numbering):
	_ensure_gl_account(
		company,
		_account_no(company_abbr, branch_code, "Liability", "TX", "2200", "01", use_advanced_numbering),
		"Tax Payable (Output VAT)",
		"Liability",
	)
	_ensure_gl_account(
		company,
		_account_no(company_abbr, branch_code, "Asset", "TX", "1400", "01", use_advanced_numbering),
		"Tax Receivable (Input VAT)",
		"Asset",
	)

	try:
		# has_single is not available on MariaDBDatabase in this stack;
		# guard by checking DocType existence instead.
		if frappe.db.exists("DocType", "Omnexa Core Settings"):
			frappe.db.set_single_value("Omnexa Core Settings", "default_vat_rate", default_vat_rate or 0)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: set default VAT rate")


def _ensure_starter_chart_of_accounts(
	company: str,
	branch: str | None = None,
	activity: str | None = None,
	use_advanced_numbering: bool | int = 0,
):
	"""Generate a production-ready IFRS-oriented CoA and seed cost centers.

	The professional CoA lives in `omnexa_accounting.utils.coa_seed_templates.BASE_COA_TEMPLATE`
	and its activity extensions. We apply it from setup wizard so every new company starts
	with a consistent, enterprise-ready hierarchy.
	"""
	try:
		if "omnexa_accounting" not in set(frappe.get_installed_apps()):
			return
		from omnexa_accounting.utils.production_readiness import generate_professional_chart_of_accounts

		generate_professional_chart_of_accounts(company=company, branch=branch, activity=activity or "General")
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: setup wizard professional CoA seed failed")

	# Seed simple cost centers for branch / departments / projects.
	try:
		if not frappe.db.exists("DocType", "Cost Center"):
			return
		cc_names = [
			f"{branch} – Branch" if branch else "Head Office – Branch",
			"Sales – Department",
			"Purchasing – Department",
			"Warehouse – Department",
			"Manufacturing – Department",
			"Finance – Department",
			"Administration – Department",
			"Projects – Cost Center",
		]
		for cc in cc_names:
			if frappe.db.exists("Cost Center", {"company": company, "cost_center_name": cc
	}):
				continue
			doc = frappe.get_doc({"doctype": "Cost Center", "company": company, "cost_center_name": cc
	})
			doc.insert(ignore_permissions=True)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: setup wizard cost center seed failed")


def _ensure_gl_account(
	company,
	account_number,
	account_name,
	account_type,
	parent_account=None,
	is_group=0,
	pl_bucket=None,
):
	def _apply_gl_labels(gl_doc) -> None:
		account_name_value = (gl_doc.account_name or "").strip()
		account_number_value = (gl_doc.account_number or "").strip()
		gl_doc.account_label = account_name_value or _("Unnamed Account")
		gl_doc.tree_label = (
			f"{account_name_value} - {account_number_value}"
			if account_name_value and account_number_value
			else (account_name_value or account_number_value or _("Unnamed Account"))
		)

	def _ensure_gl_account_doctype_binding() -> None:
		"""Ensure GL Account DocType points to omnexa_accounting controller.

		On some restored/misaligned databases, `DocType.module/app` for "Chart of Account" may incorrectly
		point to `frappe.core...`, which causes setup wizard to crash when `frappe.get_doc` tries to
		import the controller.
		"""
		try:
			if not frappe.db.exists("DocType", "Chart of Account"):
				return
			# Frappe v15 has `app` column on DocType; keep backwards-safe access.
			fields = ["module"]
			if frappe.db.has_column("DocType", "app"):
				fields.append("app")
			if frappe.db.has_column("DocType", "custom"):
				fields.append("custom")
			row = frappe.db.get_value("DocType", "Chart of Account", fields, as_dict=True) or {}

			current_module = (row.get("module") or "").strip()
			current_app = (row.get("app") or "").strip()
			# Desired binding for controller: omnexa_accounting/omnexa_accounting/doctype/gl_account/gl_account.py
			desired_module = "Omnexa Accounting"
			desired_app = "omnexa_accounting"

			needs_fix = False
			if current_module.lower() in {"core", "frappe"}:
				needs_fix = True
			if current_app and current_app.lower() == "frappe":
				needs_fix = True

			if needs_fix:
				frappe.db.set_value("DocType", "Chart of Account", "module", desired_module, update_modified=False)
				if frappe.db.has_column("DocType", "app"):
					frappe.db.set_value("DocType", "Chart of Account", "app", desired_app, update_modified=False)
				frappe.clear_cache(doctype="Chart of Account")
		except Exception:
			# Never fail setup wizard due to a repair attempt; original error will surface if still broken.
			frappe.log_error(frappe.get_traceback(), "Omnexa: ensure GL Account DocType binding")

	_ensure_gl_account_doctype_binding()

	if not frappe.db.exists("DocType", "Chart of Account"):
		frappe.throw(
			_("GL Account DocType is missing. Please run bench migrate / install omnexa_accounting."),
			title=_("Setup Wizard"),
		)

	existing = frappe.db.get_value(
		"Chart of Account",
		{"company": company, "account_number": account_number
	},
		"name",
	)
	if existing:
		# Legacy wizard runs may have created rows with missing labels.
		try:
			existing_doc = frappe.get_doc("Chart of Account", existing)
			if not (existing_doc.account_label or "").strip() or not (existing_doc.tree_label or "").strip():
				_apply_gl_labels(existing_doc)
				existing_doc.save(ignore_permissions=True)
		except Exception:
			frappe.log_error(frappe.get_traceback(), "Omnexa: backfill existing GL labels in setup")
		return existing

	doc = frappe.get_doc(
		{
			"doctype": "Chart of Account",
			"company": company,
			"account_number": account_number,
			"account_name": account_name,
			"account_type": account_type,
			"is_group": cint(is_group),
			"parent_account": parent_account,
			"pl_bucket": pl_bucket
	}
	)
	_apply_gl_labels(doc)
	doc.insert(ignore_permissions=True)
	return doc.name


def _last_insert_anchor_fieldname(doctype: str):
	"""Stable anchor at end of form (avoids insert_after on removed layout-only sections)."""
	try:
		meta = frappe.get_meta(doctype)
	except Exception:
		return None
	for df in reversed(meta.fields or []):
		if not df.fieldname or df.fieldtype in ("Tab Break", "Section Break", "Column Break"):
			continue
		return df.fieldname
	return None


def _skip_supporting_attachment_doctype(doctype: str) -> bool:
	"""Queue/log/integration doctypes should not get attachment UI fields."""
	name = (doctype or "").strip().lower()
	if not name:
		return True
	skip_patterns = (
		" sync queue",
		" access log",
		" webhook",
		" sync log",
		" audit log",
	)
	return any(p in name for p in skip_patterns) or name.endswith(" queue") or name.endswith(" log")


def ensure_company_branding_fields():
	"""Ensure Company has a dedicated logo field for branding."""
	try:
		if not frappe.db.exists("DocType", "Company"):
			return
		meta = frappe.get_meta("Company")
		if meta.has_field("company_logo"):
			return

		anchor = _last_insert_anchor_fieldname("Company")
		if not anchor:
			return

		_create_custom_fields(
			{
				"Company": [
					{
						"fieldname": "branding_section",
						"label": "Branding",
						"fieldtype": "Section Break",
						"insert_after": anchor
	},
					{
						"fieldname": "company_logo",
						"label": "Company Logo",
						"fieldtype": "Attach Image",
						"insert_after": "branding_section",
						"description": "Used as desk app logo when this company is active/default."
	},
				]
			},
			update=True,
		)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: ensure_company_branding_fields")


def ensure_global_supporting_attachment_fields():
	"""Add a clear attachment area to Omnexa primary DocTypes (non-child, non-single)."""
	try:
		doctypes = frappe.get_all(
			"DocType",
			filters={
				"module": ["like", "Omnexa%"],
				"istable": 0,
				"issingle": 0
	},
			pluck="name",
		)
		if not doctypes:
			return

		custom_fields_map = {}
		for dt in doctypes:
			if _skip_supporting_attachment_doctype(dt):
				continue
			anchor = _last_insert_anchor_fieldname(dt)
			if not anchor:
				continue
			custom_fields_map[dt] = [
				{
					"fieldname": "attachments_section",
					"label": "Attachments",
					"fieldtype": "Section Break",
					"insert_after": anchor
	},
				{
					"fieldname": "supporting_attachment",
					"label": "Supporting Attachment",
					"fieldtype": "Attach",
					"insert_after": "attachments_section"
	},
			]

		if not custom_fields_map:
			return

		_create_custom_fields(custom_fields_map, update=True)
		for dt in custom_fields_map:
			_sync_doctype_database_schema(dt)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: ensure_global_supporting_attachment_fields")


def _run_isolation_maintenance():
	"""Branch field sweep + HR workspace sync when enabled in Omnexa Core Settings."""
	try:
		from omnexa_core.omnexa_core.isolation_settings import get_isolation_settings

		settings = get_isolation_settings()
		if settings.get("auto_branch_field_sweep"):
			from omnexa_core.omnexa_core.branch_field_sweep import sweep_branch_fields

			sweep_branch_fields(dry_run=0, backfill=1)
	except Exception:
		frappe.log_error(frappe.get_traceback(), "Omnexa: branch field sweep")

	try:
		from omnexa_hr.workspace.hr_workspace import sync_hr_workspace_menu

		sync_hr_workspace_menu()
	except Exception:
		pass

	try:
		from omnexa_healthcare.workspace.healthcare_workspace import sync_healthcare_workspace_menu

		if frappe.db.exists("DocType", "Healthcare Facility Profile"):
			sync_healthcare_workspace_menu(save=True, rebuild=True)
	except Exception:
		pass


def before_tests():
	from omnexa_core.omnexa_core.test_data import prepare_test_suite

	prepare_test_suite()
	try:
		if not frappe.db.exists("User", "executive@demo.finance"):
			from omnexa_core.omnexa_core.finance_demo.finance_role_demo import seed_finance_role_demo

			seed_finance_role_demo()
		if frappe.db.count("Consumer Finance Case") < 1:
			from omnexa_core.omnexa_core.finance_demo.finance_vertical_bpe import seed_all_finance_vertical_demos

			seed_all_finance_vertical_demos()
		frappe.db.commit()
	except Exception:
		frappe.log_error(frappe.get_traceback(), "omnexa_core before_tests: finance demo seed")
