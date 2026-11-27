"""Configured source-discovery behavior and URL safety."""
import hashlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "generator"))

import source_discovery  # noqa: E402


class FakeResponse:
    def __init__(self, body: bytes, url: str, headers=None):
        self._body = body
        self._url = url
        self.headers = headers or {}

    def read(self):
        return self._body

    def geturl(self):
        return self._url

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


class FakeOpener:
    def __init__(self, response):
        self.response = response
        self.requests = []

    def open(self, request, timeout=None):
        self.requests.append((request.full_url, timeout))
        return self.response


class SequentialOpener:
    def __init__(self, outcomes):
        self.outcomes = iter(outcomes)

    def open(self, _request, timeout=None):
        outcome = next(self.outcomes)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def write_config(root: Path) -> Path:
    config = {
        "version": 1,
        "applications": {
            "oracle-fusion": {
                "aliases": ["oracle", "ofc"],
                "allowed_url_prefixes": [
                    "https://docs.oracle.com/en/cloud/saas/",
                ],
                "modules": {
                    "ast": {
                        "aliases": ["fixed-assets"],
                        "materials": [
                            {
                                "id": "using-assets",
                                "kind": "process-guide",
                                "url": "https://docs.oracle.com/en/cloud/saas/financials/26d/faalm/using-assets.pdf",
                                "local_path": "source/oracle_pdf/faalm_26d_using-assets.pdf",
                            }
                        ],
                    }
                },
            }
        },
    }
    path = root / "discovery_sources.yaml"
    path.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
    return path


class SourceDiscoveryTests(unittest.TestCase):
    def test_request_resolves_application_and_module_aliases(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = source_discovery.load_config(write_config(Path(tmp)))
        app_id, module_id, _app, module = source_discovery.resolve_request(
            cfg, "OFC", "fixed-assets"
        )
        self.assertEqual((app_id, module_id), ("oracle-fusion", "ast"))
        self.assertEqual(module["materials"][0]["id"], "using-assets")

    def test_unknown_application_or_module_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = source_discovery.load_config(write_config(Path(tmp)))
        with self.assertRaisesRegex(source_discovery.DiscoveryConfigError, "application"):
            source_discovery.resolve_request(cfg, "hexagon", "ast")
        with self.assertRaisesRegex(source_discovery.DiscoveryConfigError, "module"):
            source_discovery.resolve_request(cfg, "oracle", "payroll")

    def test_config_rejects_material_outside_application_allowlist(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_config(Path(tmp))
            config = yaml.safe_load(path.read_text(encoding="utf-8"))
            config["applications"]["oracle-fusion"]["modules"]["ast"]["materials"][0][
                "url"
            ] = "https://example.com/using-assets.pdf"
            path.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
            with self.assertRaisesRegex(
                source_discovery.DiscoveryConfigError, "outside the configured"
            ):
                source_discovery.load_config(path)

    def test_prefix_matching_does_not_allow_host_or_path_lookalikes(self):
        roots = ["https://docs.oracle.com/en/cloud/saas/"]
        self.assertTrue(
            source_discovery.is_url_allowed(
                "https://docs.oracle.com/en/cloud/saas/financials/books.html", roots
            )
        )
        self.assertFalse(
            source_discovery.is_url_allowed(
                "https://docs.oracle.com.evil.test/en/cloud/saas/file.pdf", roots
            )
        )
        self.assertFalse(
            source_discovery.is_url_allowed(
                "https://docs.oracle.com/en/cloud/saas-evil/file.pdf", roots
            )
        )
        self.assertFalse(
            source_discovery.is_url_allowed(
                "https://docs.oracle.com/en/cloud/saas/../private/file.pdf", roots
            )
        )
        self.assertFalse(
            source_discovery.is_url_allowed(
                "https://docs.oracle.com/en/cloud/saas/%2e%2e/private/file.pdf", roots
            )
        )
        self.assertFalse(
            source_discovery.is_url_allowed(
                "https://docs.oracle.com/en/cloud/saas%2fprivate/file.pdf", roots
            )
        )
        self.assertFalse(
            source_discovery.is_url_allowed(
                "https://docs.oracle.com/en/cloud/saas/%252e%252e%252fprivate/file.pdf",
                roots,
            )
        )

    def test_apex_domain_prefix_allows_that_domain_and_its_subdomains(self):
        roots = ["https://client.example/"]
        for url in (
            "https://client.example/city-services",
            "https://www.client.example/build-invest-grow",
            "https://my.client.example/",
            "https://enterprisearchitecture.client.example/v1/C2C-BIL-01",
        ):
            self.assertTrue(source_discovery.is_url_allowed(url, roots), url)
        for url in (
            "https://client.example.evil.test/file",
            "https://notclient.example/",
            "https://evil.not.client.example.example/",
            "http://www.client.example/",
        ):
            self.assertFalse(source_discovery.is_url_allowed(url, roots), url)

    def test_path_and_subdomain_prefixes_stay_exact(self):
        self.assertFalse(
            source_discovery.is_url_allowed(
                "https://cdn.docs.hexagonppm.com/file",
                ["https://docs.hexagonppm.com/"],
            )
        )
        self.assertFalse(
            source_discovery.is_url_allowed(
                "https://other.www.client.example/page",
                ["https://www.client.example/"],
            )
        )

    def test_shared_prefixes_apply_to_every_application(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_config(Path(tmp))
            config = yaml.safe_load(path.read_text(encoding="utf-8"))
            config["shared_url_prefixes"] = ["https://client.example/"]
            path.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
            loaded = source_discovery.load_config(path)
        prefixes = loaded["applications"]["oracle-fusion"]["allowed_url_prefixes"]
        self.assertIn("https://client.example/", prefixes)
        self.assertTrue(
            source_discovery.is_url_allowed(
                "https://www.client.example/city-services", prefixes
            )
        )

    def test_fetch_rejects_a_redirect_that_leaves_the_allowlist(self):
        roots = ["https://docs.oracle.com/en/cloud/saas/"]
        opener = FakeOpener(FakeResponse(b"payload", "https://cdn.example.com/file.pdf"))
        with self.assertRaisesRegex(source_discovery.DiscoveryAccessError, "redirect"):
            source_discovery.fetch_url(
                "https://docs.oracle.com/en/cloud/saas/file.pdf",
                roots,
                opener=opener,
            )

    def test_redirect_handler_blocks_disallowed_intermediate_target(self):
        handler = source_discovery._GuardedRedirectHandler(  # noqa: SLF001
            ["https://docs.oracle.com/en/cloud/saas/"]
        )
        request = source_discovery.urllib.request.Request(
            "https://docs.oracle.com/en/cloud/saas/file.pdf"
        )
        with self.assertRaisesRegex(source_discovery.DiscoveryAccessError, "redirect"):
            handler.redirect_request(
                request,
                None,
                302,
                "Found",
                {},
                "https://example.com/file.pdf",
            )

    def test_pdf_material_rejects_html_landing_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = source_discovery.load_config(write_config(root))
            _app_id, _module_id, app, module = source_discovery.resolve_request(
                cfg, "oracle", "ast"
            )
            opener = FakeOpener(
                FakeResponse(
                    b"<html>login required</html>",
                    "https://docs.oracle.com/en/cloud/saas/financials/26d/faalm/using-assets.pdf",
                    {"Content-Type": "text/html"},
                )
            )
            report = source_discovery.check_module(root, app, module, opener=opener)
        self.assertEqual(report["materials"][0]["status"], "unavailable")
        self.assertIn("PDF", report["materials"][0]["error"])

    def test_repository_path_rejects_symlink_escape(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            root = Path(tmp)
            link = root / "source"
            try:
                os.symlink(outside, link, target_is_directory=True)
            except OSError as exc:
                self.skipTest(f"symlinks unavailable: {exc}")
            with self.assertRaisesRegex(
                source_discovery.DiscoveryConfigError, "outside the repository"
            ):
                source_discovery.safe_repo_path(root, "source/escaped.pdf")

    def test_existing_local_material_is_compared_before_remote_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            config_path = write_config(root)
            local = root / "source/oracle_pdf/faalm_26d_using-assets.pdf"
            local.parent.mkdir(parents=True)
            local.write_bytes(b"%PDF-old")
            cfg = source_discovery.load_config(config_path)
            _app_id, _module_id, app, module = source_discovery.resolve_request(
                cfg, "oracle", "ast"
            )
            opener = FakeOpener(
                FakeResponse(
                    b"%PDF-new",
                    "https://docs.oracle.com/en/cloud/saas/financials/26d/faalm/using-assets.pdf",
                    {"ETag": '"v2"', "Last-Modified": "Wed, 07 Oct 2026 12:00:00 GMT"},
                )
            )
            report = source_discovery.check_module(
                root, app, module, opener=opener, checked_at="2026-10-07"
            )
        item = report["materials"][0]
        self.assertEqual(item["status"], "updated")
        self.assertEqual(item["baseline_sha256"], hashlib.sha256(b"%PDF-old").hexdigest())
        self.assertEqual(item["remote_sha256"], hashlib.sha256(b"%PDF-new").hexdigest())
        self.assertEqual(item["etag"], '"v2"')

    def test_missing_local_material_is_reported_as_new(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = source_discovery.load_config(write_config(root))
            _app_id, _module_id, app, module = source_discovery.resolve_request(
                cfg, "oracle", "ast"
            )
            opener = FakeOpener(
                FakeResponse(
                    b"%PDF-first",
                    "https://docs.oracle.com/en/cloud/saas/financials/26d/faalm/using-assets.pdf",
                )
            )
            report = source_discovery.check_module(root, app, module, opener=opener)
        self.assertEqual(report["materials"][0]["status"], "new")

    def test_unchanged_material_uses_content_hash_not_only_headers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg_path = write_config(root)
            local = root / "source/oracle_pdf/faalm_26d_using-assets.pdf"
            local.parent.mkdir(parents=True)
            local.write_bytes(b"%PDF-same")
            cfg = source_discovery.load_config(cfg_path)
            _app_id, _module_id, app, module = source_discovery.resolve_request(
                cfg, "oracle", "ast"
            )
            opener = FakeOpener(
                FakeResponse(
                    b"%PDF-same",
                    "https://docs.oracle.com/en/cloud/saas/financials/26d/faalm/using-assets.pdf",
                )
            )
            report = source_discovery.check_module(root, app, module, opener=opener)
        self.assertEqual(report["materials"][0]["status"], "unchanged")

    def test_download_writes_version_beside_existing_file_and_updates_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg_path = write_config(root)
            local = root / "source/oracle_pdf/faalm_26d_using-assets.pdf"
            local.parent.mkdir(parents=True)
            local.write_bytes(b"%PDF-old")
            cfg = source_discovery.load_config(cfg_path)
            _app_id, _module_id, app, module = source_discovery.resolve_request(
                cfg, "oracle", "ast"
            )
            response = FakeResponse(
                b"%PDF-new",
                "https://docs.oracle.com/en/cloud/saas/financials/26d/faalm/using-assets.pdf",
            )
            report = source_discovery.check_module(
                root, app, module, opener=FakeOpener(response)
            )
            state_path = root / "source/.discovery_state.json"
            written = source_discovery.apply_downloads(
                root,
                "oracle-fusion",
                "ast",
                module,
                report,
                state_path,
                opener=FakeOpener(response),
            )
            self.assertEqual(local.read_bytes(), b"%PDF-old")
            self.assertEqual(len(written), 1)
            self.assertEqual(written[0].read_bytes(), b"%PDF-new")
            self.assertNotEqual(written[0], local)
            self.assertTrue(state_path.exists())
            second = source_discovery.check_module(
                root,
                app,
                module,
                opener=FakeOpener(response),
            )
            self.assertEqual(second["materials"][0]["status"], "unchanged")
            self.assertEqual(
                second["materials"][0]["baseline_path"],
                written[0].relative_to(root).as_posix(),
            )

    def test_downloads_are_not_partially_written_when_later_fetch_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = write_config(root)
            config = yaml.safe_load(path.read_text(encoding="utf-8"))
            materials = config["applications"]["oracle-fusion"]["modules"]["ast"][
                "materials"
            ]
            materials.append(
                {
                    "id": "implementing-assets",
                    "kind": "process-guide",
                    "url": "https://docs.oracle.com/en/cloud/saas/financials/26d/faias/implementing-assets.pdf",
                    "local_path": "source/oracle_pdf/faias_26d_implementing-assets.pdf",
                }
            )
            path.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
            cfg = source_discovery.load_config(path)
            _app_id, _module_id, app, module = source_discovery.resolve_request(
                cfg, "oracle", "ast"
            )
            report = {
                "checked_at": "2026-10-07",
                "materials": [
                    {
                        "id": item["id"],
                        "status": "new",
                        "remote_sha256": hashlib.sha256(b"%PDF-new").hexdigest(),
                    }
                    for item in module["materials"]
                ],
            }
            first_url = module["materials"][0]["url"]
            opener = SequentialOpener(
                [
                    FakeResponse(b"%PDF-new", first_url),
                    OSError("second source failed"),
                ]
            )
            with self.assertRaises(source_discovery.DiscoveryAccessError):
                source_discovery.apply_downloads(
                    root,
                    "oracle-fusion",
                    "ast",
                    module,
                    report,
                    root / "source/.discovery_state.json",
                    opener=opener,
                    allowed_prefixes=app["allowed_url_prefixes"],
                )
            self.assertFalse(
                (root / module["materials"][0]["local_path"]).exists()
            )
            self.assertFalse((root / "source/.discovery_state.json").exists())

    def test_state_failure_rolls_back_downloaded_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = source_discovery.load_config(write_config(root))
            _app_id, _module_id, app, module = source_discovery.resolve_request(
                cfg, "oracle", "ast"
            )
            payload = b"%PDF-new"
            report = {
                "checked_at": "2026-10-07",
                "materials": [
                    {
                        "id": module["materials"][0]["id"],
                        "status": "new",
                        "remote_sha256": hashlib.sha256(payload).hexdigest(),
                    }
                ],
            }
            blocked_parent = root / "blocked"
            blocked_parent.write_text("not a directory", encoding="utf-8")
            with self.assertRaises(OSError):
                source_discovery.apply_downloads(
                    root,
                    "oracle-fusion",
                    "ast",
                    module,
                    report,
                    blocked_parent / "state.json",
                    opener=FakeOpener(
                        FakeResponse(payload, module["materials"][0]["url"])
                    ),
                    allowed_prefixes=app["allowed_url_prefixes"],
                )
            self.assertFalse(
                (root / module["materials"][0]["local_path"]).exists()
            )

    def test_malformed_yaml_uses_configuration_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.yaml"
            path.write_text("applications: [", encoding="utf-8")
            with self.assertRaises(source_discovery.DiscoveryConfigError):
                source_discovery.load_config(path)

    def test_non_string_material_path_uses_configuration_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = write_config(Path(tmp))
            config = yaml.safe_load(path.read_text(encoding="utf-8"))
            config["applications"]["oracle-fusion"]["modules"]["ast"]["materials"][0][
                "local_path"
            ] = 1
            path.write_text(yaml.safe_dump(config, sort_keys=False), encoding="utf-8")
            with self.assertRaises(source_discovery.DiscoveryConfigError):
                source_discovery.load_config(path)


if __name__ == "__main__":
    unittest.main()
