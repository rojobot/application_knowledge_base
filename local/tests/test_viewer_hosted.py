import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
from viewer_import import load_viewer_server  # noqa: E402

server = load_viewer_server()


def handler(address="127.0.0.1", user=None):
    """A Handler without a socket: only client_address and headers are read by user/admin."""
    h = server.Handler.__new__(server.Handler)
    h.client_address = (address, 5000)
    h.headers = {server.USER_HEADER: user} if user is not None else {}
    h.headers = SimpleNamespace(get=lambda name, default="", d=h.headers: d.get(name, default))
    return h


class HostedModeTests(unittest.TestCase):
    def setUp(self):
        saved = {k: getattr(server, k) for k in ("AUTH_MODE", "ADMIN", "ADMIN_USERS", "TRUSTED_PROXIES")}
        for key, value in saved.items():
            self.addCleanup(setattr, server, key, value)
        server.AUTH_MODE = "proxy"
        server.ADMIN_USERS = {"alice"}
        server.TRUSTED_PROXIES = {"127.0.0.1"}

    def test_listed_user_is_admin_case_insensitive(self):
        self.assertTrue(handler(user="Alice").admin)

    def test_unlisted_or_missing_user_is_not_admin(self):
        self.assertFalse(handler(user="bob").admin)
        self.assertFalse(handler().admin)

    def test_header_from_untrusted_address_is_ignored(self):
        h = handler(address="10.0.0.9", user="alice")
        self.assertEqual(h.user, "")
        self.assertFalse(h.admin)

    def test_local_mode_uses_the_admin_flag(self):
        server.AUTH_MODE = "local"
        server.ADMIN = True
        self.assertTrue(handler().admin)

    def test_signed_in_user_is_the_approver(self):
        _, meta = server.split_meta({"in_scope": True, "approved_by": "typed"}, "alice")
        self.assertEqual(meta["approved_by"], "alice")

    def test_read_only_blocks_editing_even_for_administrators(self):
        server.READ_ONLY, saved = True, server.READ_ONLY
        self.addCleanup(setattr, server, "READ_ONLY", saved)
        h = handler(user="alice")
        self.assertTrue(h.admin)
        self.assertFalse(h.editable)
        server.READ_ONLY = False
        self.assertTrue(h.editable)


if __name__ == "__main__":
    unittest.main()
