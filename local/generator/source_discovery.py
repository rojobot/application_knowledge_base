"""Allowlisted, update-first source discovery for configured applications/modules."""
from __future__ import annotations

import hashlib
import json
import re
import tempfile
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import yaml


class DiscoveryConfigError(ValueError):
    """The discovery request or its configuration is invalid."""


class DiscoveryAccessError(RuntimeError):
    """A configured source could not be accessed safely."""


def _normal(value: str) -> str:
    return str(value).strip().lower()


def _hostname(netloc: str) -> str | None:
    """Return a lowercase hostname, rejecting userinfo and non-HTTPS ports."""
    if "@" in netloc:
        return None
    host = netloc.lower()
    if host.startswith("["):
        return None
    if ":" in host:
        host, port = host.rsplit(":", 1)
        if port != "443":
            return None
    return host or None


def _host_matches(candidate_netloc: str, prefix_netloc: str, prefix_path: str) -> bool:
    """Match the prefix host, and an apex site prefix's own subdomains."""
    if candidate_netloc.lower() == prefix_netloc.lower():
        return True
    if prefix_path.rstrip("/"):
        return False
    candidate = _hostname(candidate_netloc)
    prefix = _hostname(prefix_netloc)
    if not candidate or not prefix:
        return False
    labels = prefix.split(".")
    if len(labels) != 2 or not all(label.isascii() and label.isalnum() for label in labels):
        return False
    return candidate == prefix or candidate.endswith("." + prefix)


def is_url_allowed(url: str, allowed_prefixes: list[str]) -> bool:
    """Return whether URL is within one of the configured scheme/host/path roots.

    A whole-site prefix whose host is an apex domain (for example
    ``https://client.example/``) also allows that domain's subdomains. A prefix
    with a path, or a host that already names a subdomain, stays exact.
    """
    candidate = urlsplit(url)
    if candidate.scheme != "https" or not candidate.netloc:
        return False
    raw_path = candidate.path.lower()
    if "\\" in candidate.path or re.search(r"%(?:25|2e|2f|5c)", raw_path):
        return False
    if any(segment in {".", ".."} for segment in candidate.path.split("/")):
        return False
    for raw_prefix in allowed_prefixes:
        prefix = urlsplit(raw_prefix)
        root_path = prefix.path.rstrip("/")
        if (
            candidate.scheme == prefix.scheme
            and _host_matches(candidate.netloc, prefix.netloc, prefix.path)
            and (
                candidate.path == root_path
                or candidate.path.startswith(root_path + "/")
            )
        ):
            return True
    return False


def _validate_local_path(value: str, context: str) -> None:
    path = Path(value)
    if path.is_absolute() or ".." in path.parts:
        raise DiscoveryConfigError(f"{context}: local_path must stay inside the repository")


def safe_repo_path(root: Path, relative: str) -> Path:
    """Resolve a configured repository path without permitting symlink escapes."""
    root = root.resolve()
    target = (root / relative).resolve(strict=False)
    if not target.is_relative_to(root):
        raise DiscoveryConfigError(
            f"configured local_path resolves outside the repository: {relative}"
        )
    return target


def load_config(path: Path) -> dict:
    """Load and validate discovery source configuration."""
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise DiscoveryConfigError(f"invalid YAML in {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise DiscoveryConfigError("discovery source config must be a mapping")
    if data.get("version") != 1:
        raise DiscoveryConfigError("discovery source config version must be 1")
    shared_prefixes = data.get("shared_url_prefixes", [])
    if not isinstance(shared_prefixes, list) or not all(
        isinstance(prefix, str) for prefix in shared_prefixes
    ):
        raise DiscoveryConfigError("shared_url_prefixes must be a list of strings")
    for prefix in shared_prefixes:
        parsed = urlsplit(prefix)
        if parsed.scheme != "https" or not parsed.netloc:
            raise DiscoveryConfigError(
                "shared URL prefixes must be absolute HTTPS URLs"
            )
    applications = data.get("applications")
    if not isinstance(applications, dict) or not applications:
        raise DiscoveryConfigError("applications must be a non-empty mapping")

    known_apps: set[str] = set()
    for app_id, app in applications.items():
        app_context = f"application {app_id}"
        if not isinstance(app_id, str):
            raise DiscoveryConfigError("application IDs must be strings")
        if not isinstance(app, dict):
            raise DiscoveryConfigError(f"{app_context}: configuration must be a mapping")
        aliases = app.get("aliases", [])
        if not isinstance(aliases, list) or not all(
            isinstance(alias, str) for alias in aliases
        ):
            raise DiscoveryConfigError(f"{app_context}: aliases must be a list of strings")
        names = {_normal(app_id), *(_normal(x) for x in aliases)}
        overlap = known_apps.intersection(names)
        if overlap:
            raise DiscoveryConfigError(
                f"{app_context}: duplicate application name or alias {sorted(overlap)[0]}"
            )
        known_apps.update(names)

        prefixes = app.get("allowed_url_prefixes")
        if not isinstance(prefixes, list) or not prefixes:
            raise DiscoveryConfigError(f"{app_context}: allowed_url_prefixes is required")
        prefixes = list(dict.fromkeys([*prefixes, *shared_prefixes]))
        app["allowed_url_prefixes"] = prefixes
        for prefix in prefixes:
            if not isinstance(prefix, str):
                raise DiscoveryConfigError(
                    f"{app_context}: allowed URL prefixes must be strings"
                )
            parsed = urlsplit(prefix)
            if parsed.scheme != "https" or not parsed.netloc:
                raise DiscoveryConfigError(
                    f"{app_context}: allowed URL prefixes must be absolute HTTPS URLs"
                )

        modules = app.get("modules")
        if not isinstance(modules, dict) or not modules:
            raise DiscoveryConfigError(f"{app_context}: modules must be a non-empty mapping")
        known_modules: set[str] = set()
        for module_id, module in modules.items():
            module_context = f"{app_context}, module {module_id}"
            if not isinstance(module_id, str):
                raise DiscoveryConfigError(f"{app_context}: module IDs must be strings")
            if not isinstance(module, dict):
                raise DiscoveryConfigError(
                    f"{module_context}: configuration must be a mapping"
                )
            module_aliases = module.get("aliases", [])
            if not isinstance(module_aliases, list) or not all(
                isinstance(alias, str) for alias in module_aliases
            ):
                raise DiscoveryConfigError(
                    f"{module_context}: aliases must be a list of strings"
                )
            module_names = {
                _normal(module_id),
                *(_normal(x) for x in module_aliases),
            }
            overlap = known_modules.intersection(module_names)
            if overlap:
                raise DiscoveryConfigError(
                    f"{module_context}: duplicate module name or alias {sorted(overlap)[0]}"
                )
            known_modules.update(module_names)
            materials = module.get("materials")
            if not isinstance(materials, list) or not materials:
                raise DiscoveryConfigError(f"{module_context}: materials is required")
            material_ids: set[str] = set()
            for material in materials:
                if not isinstance(material, dict):
                    raise DiscoveryConfigError(
                        f"{module_context}: each material must be a mapping"
                    )
                material_id = material.get("id")
                url = material.get("url")
                local_path = material.get("local_path")
                if (
                    not isinstance(material_id, str)
                    or not material_id
                    or material_id in material_ids
                ):
                    raise DiscoveryConfigError(
                        f"{module_context}: material IDs must be non-empty unique strings"
                    )
                material_ids.add(material_id)
                if not isinstance(url, str) or not is_url_allowed(url, prefixes):
                    raise DiscoveryConfigError(
                        f"{module_context}, material {material_id}: URL is outside the configured allowlist"
                    )
                if not isinstance(local_path, str) or not local_path:
                    raise DiscoveryConfigError(
                        f"{module_context}, material {material_id}: local_path must be a string"
                    )
                if "kind" in material and not isinstance(material["kind"], str):
                    raise DiscoveryConfigError(
                        f"{module_context}, material {material_id}: kind must be a string"
                    )
                _validate_local_path(local_path, f"{module_context}, material {material_id}")
                safe_repo_path(path.parent, local_path)
    return data


def _resolve_named(items: dict, requested: str, kind: str):
    wanted = _normal(requested)
    for item_id, item in items.items():
        names = {_normal(item_id), *(_normal(x) for x in item.get("aliases", []))}
        if wanted in names:
            return item_id, item
    raise DiscoveryConfigError(f"unknown {kind} {requested!r}")


def resolve_request(config: dict, application: str, module: str):
    """Resolve case-insensitive IDs or aliases for an application/module request."""
    app_id, app = _resolve_named(config["applications"], application, "application")
    module_id, module_data = _resolve_named(app["modules"], module, "module")
    return app_id, module_id, app, module_data


class _GuardedRedirectHandler(urllib.request.HTTPRedirectHandler):
    def __init__(self, allowed_prefixes: list[str]):
        super().__init__()
        self.allowed_prefixes = allowed_prefixes

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = urljoin(req.full_url, newurl)
        if not is_url_allowed(target, self.allowed_prefixes):
            raise DiscoveryAccessError(
                f"redirect leaves the configured URL allowlist: {target}"
            )
        return super().redirect_request(req, fp, code, msg, headers, target)


def _default_opener(allowed_prefixes: list[str]):
    return urllib.request.build_opener(_GuardedRedirectHandler(allowed_prefixes))


def fetch_url(
    url: str,
    allowed_prefixes: list[str],
    *,
    opener=None,
    timeout: int = 60,
) -> dict:
    """Fetch one configured URL while enforcing the allowlist on redirects."""
    if not is_url_allowed(url, allowed_prefixes):
        raise DiscoveryAccessError(f"URL is outside the configured allowlist: {url}")
    opener = opener or _default_opener(allowed_prefixes)
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "erp-discovery/1.0 configured-source-check"},
    )
    try:
        with opener.open(request, timeout=timeout) as response:
            final_url = response.geturl()
            if not is_url_allowed(final_url, allowed_prefixes):
                raise DiscoveryAccessError(
                    f"redirect leaves the configured URL allowlist: {final_url}"
                )
            content = response.read()
            return {
                "content": content,
                "final_url": final_url,
                "etag": response.headers.get("ETag"),
                "last_modified": response.headers.get("Last-Modified"),
                "content_type": response.headers.get("Content-Type"),
            }
    except DiscoveryAccessError:
        raise
    except (OSError, urllib.error.URLError) as exc:
        raise DiscoveryAccessError(f"could not retrieve {url}: {exc}") from exc


def _sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _validate_payload(material: dict, fetched: dict) -> None:
    expected_pdf = (
        Path(material["local_path"]).suffix.lower() == ".pdf"
        or urlsplit(material["url"]).path.lower().endswith(".pdf")
    )
    if expected_pdf and not fetched["content"].startswith(b"%PDF-"):
        raise DiscoveryAccessError(
            f"{material['id']}: expected a PDF but the configured URL returned "
            f"{fetched.get('content_type') or 'unknown content'}"
        )


def _local_baselines(path: Path) -> list[Path]:
    candidates = [path] if path.exists() else []
    candidates.extend(
        item
        for item in path.parent.glob(f"{path.stem}.discovered-*{path.suffix}")
        if item.is_file()
    )
    return candidates


def check_module(
    root: Path,
    application: dict,
    module: dict,
    *,
    opener=None,
    checked_at: str | None = None,
) -> dict:
    """Compare every configured remote material with its existing local baseline."""
    checked_at = checked_at or date.today().isoformat()
    prefixes = application["allowed_url_prefixes"]
    results = []
    for material in module["materials"]:
        local_path = safe_repo_path(root, material["local_path"])
        baseline_paths = _local_baselines(local_path)
        try:
            fetched = fetch_url(material["url"], prefixes, opener=opener)
            _validate_payload(material, fetched)
            remote_hash = _sha256(fetched["content"])
            local_hashes = {
                path: _sha256(path.read_bytes()) for path in baseline_paths
            }
            matching = next(
                (path for path, digest in local_hashes.items() if digest == remote_hash),
                None,
            )
            baseline_path = matching or (
                max(baseline_paths, key=lambda path: path.stat().st_mtime_ns)
                if baseline_paths
                else None
            )
            baseline_hash = local_hashes.get(baseline_path)
            status = "new" if not baseline_paths else "unchanged" if matching else "updated"
            results.append(
                {
                    "id": material["id"],
                    "kind": material.get("kind", "other"),
                    "url": material["url"],
                    "final_url": fetched["final_url"],
                    "local_path": material["local_path"],
                    "status": status,
                    "baseline_path": (
                        baseline_path.relative_to(root).as_posix()
                        if baseline_path
                        else None
                    ),
                    "baseline_sha256": baseline_hash,
                    "remote_sha256": remote_hash,
                    "etag": fetched["etag"],
                    "last_modified": fetched["last_modified"],
                    "content_type": fetched["content_type"],
                    "checked_at": checked_at,
                }
            )
        except DiscoveryAccessError as exc:
            results.append(
                {
                    "id": material["id"],
                    "kind": material.get("kind", "other"),
                    "url": material["url"],
                    "local_path": material["local_path"],
                    "status": "unavailable",
                    "error": str(exc),
                    "checked_at": checked_at,
                }
            )
    return {
        "checked_at": checked_at,
        "materials": results,
        "summary": {
            status: sum(1 for item in results if item["status"] == status)
            for status in ("unchanged", "updated", "new", "unavailable")
        },
    }


def _versioned_path(path: Path, checked_at: str, digest: str) -> Path:
    compact_date = re.sub(r"[^0-9]", "", checked_at)[:8] or "undated"
    return path.with_name(
        f"{path.stem}.discovered-{compact_date}-{digest[:8]}{path.suffix}"
    )


def apply_downloads(
    root: Path,
    application_id: str,
    module_id: str,
    module: dict,
    report: dict,
    state_path: Path,
    *,
    opener=None,
    allowed_prefixes: list[str] | None = None,
) -> list[Path]:
    """Store approved new/updated materials beside baselines and update state."""
    allowed_prefixes = allowed_prefixes or [
        _url_root(item["url"]) for item in module["materials"]
    ]
    by_id = {item["id"]: item for item in report["materials"]}
    written: list[Path] = []
    state = {}
    if state_path.exists():
        state = json.loads(state_path.read_text(encoding="utf-8"))
    entries = state.setdefault("materials", {})

    staged = []
    for material in module["materials"]:
        finding = by_id[material["id"]]
        if finding["status"] not in {"new", "updated"}:
            continue
        fetched = fetch_url(material["url"], allowed_prefixes, opener=opener)
        _validate_payload(material, fetched)
        digest = _sha256(fetched["content"])
        if digest != finding["remote_sha256"]:
            raise DiscoveryAccessError(
                f"{material['id']}: remote content changed after the check; run discovery again"
            )
        configured_path = safe_repo_path(root, material["local_path"])
        destination = (
            configured_path
            if not configured_path.exists()
            else _versioned_path(configured_path, report["checked_at"], digest)
        )
        destination = safe_repo_path(root, destination.relative_to(root).as_posix())
        staged.append((material, fetched, digest, destination))

    for material, fetched, digest, destination in staged:
        key = f"{application_id}/{module_id}/{material['id']}"
        entries[key] = {
            "url": material["url"],
            "stored_path": destination.relative_to(root).as_posix(),
            "sha256": digest,
            "checked_at": report["checked_at"],
            "etag": fetched["etag"],
            "last_modified": fetched["last_modified"],
        }

    source_temps: list[tuple[Path, Path]] = []
    state_tmp: Path | None = None
    committed: list[Path] = []
    try:
        for _material, fetched, _digest, destination in staged:
            destination.parent.mkdir(parents=True, exist_ok=True)
            if destination.exists():
                raise DiscoveryAccessError(
                    f"download destination appeared after the check: {destination}"
                )
            with tempfile.NamedTemporaryFile(
                mode="wb",
                prefix=f".{destination.name}.",
                suffix=".tmp",
                dir=destination.parent,
                delete=False,
            ) as handle:
                handle.write(fetched["content"])
                source_temps.append((Path(handle.name), destination))

        if staged:
            state_path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                prefix=f".{state_path.name}.",
                suffix=".tmp",
                dir=state_path.parent,
                delete=False,
            ) as handle:
                handle.write(json.dumps(state, indent=2, sort_keys=True) + "\n")
                state_tmp = Path(handle.name)

        for temp_path, destination in source_temps:
            temp_path.replace(destination)
            committed.append(destination)
            written.append(destination)
        if state_tmp is not None:
            state_tmp.replace(state_path)
        return written
    except Exception:
        for destination in committed:
            destination.unlink(missing_ok=True)
        raise
    finally:
        for temp_path, _destination in source_temps:
            temp_path.unlink(missing_ok=True)
        if state_tmp is not None:
            state_tmp.unlink(missing_ok=True)


def _url_root(url: str) -> str:
    """Use the configured material's directory as a narrow fallback allowlist."""
    parsed = urlsplit(url)
    directory = parsed.path.rsplit("/", 1)[0] + "/"
    return f"{parsed.scheme}://{parsed.netloc}{directory}"
