"""Nothing the site publishes cites the client's own web site (client.example stands in for the real domain). This checks
the catalogs and the documents they link; the Hub's pages are checked in test_no_client_web_source_hub.py (REX / BPH split)."""
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CLIENT_WEB = re.compile(r"client\.example", re.I)


def published_sources():
    yield from (REPO / "data" / "collected" / "catalog").glob("*.yaml")
    # docs/*.md are published when a catalog links to them.
    linked = set()
    for catalog in (REPO / "data" / "collected" / "catalog").glob("*.yaml"):
        linked.update(re.findall(r"docs/([\w.-]+\.md)", catalog.read_text(encoding="utf-8")))
    yield from (REPO / "docs" / name for name in sorted(linked) if (REPO / "docs" / name).is_file())


class NoClientWebSourceTests(unittest.TestCase):
    def test_no_published_source_cites_the_client_web_site(self):
        hits = [f"{path.relative_to(REPO)}:{n}" for path in published_sources()
                for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1) if CLIENT_WEB.search(line)]
        self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main()
