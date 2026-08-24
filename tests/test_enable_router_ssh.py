import importlib.util
import pathlib
import string
import sys
import types
from contextlib import redirect_stderr
from io import StringIO
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]

# Keep these unit tests focused on the pure SSH helpers. The real router/API
# modules are exercised during integration testing on supported hardware.
api_client = types.ModuleType("api_client")
api_client.RouterClient = object
sys.modules.setdefault("api_client", api_client)

router_api = types.ModuleType("router_api")
sys.modules.setdefault("router_api", router_api)

shared = types.ModuleType("shared")
shared.__path__ = []
sys.modules.setdefault("shared", shared)
auth_store = types.ModuleType("shared.auth_store")
auth_store.load_credentials = lambda: (None, None, False)
sys.modules.setdefault("shared.auth_store", auth_store)

spec = importlib.util.spec_from_file_location(
    "enable_router_ssh", ROOT / "enable_router_ssh.py"
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class PasswordTests(unittest.TestCase):
    def test_md5_crypt_known_vector(self):
        self.assertEqual(
            module.md5_crypt("test-password"),
            "$1$fbssh$IKfVAaYtv57lTTpZYtR.G1",
        )

    def test_generated_password_shape(self):
        password = module.generate_password()
        allowed = set(string.ascii_letters + string.digits + "@%+=_")
        self.assertEqual(len(password), 18)
        self.assertTrue(set(password) <= allowed)


class PayloadTests(unittest.TestCase):
    def setUp(self):
        self.root_hash = module.md5_crypt("test-password")

    def test_default_payload_only_replaces_root_hash(self):
        payload = module.make_payload(self.root_hash)
        self.assertIn('$1 == "root"', payload)
        self.assertNotIn("daemon:*:0:0:99999", payload)
        self.assertNotIn("uci add firewall include", payload)

    def test_default_payload_uses_lan_scoped_firewall_rule(self):
        payload = module.make_payload(self.root_hash)
        self.assertIn('-i "$LAN_IF" -d \'192.168.8.1\'', payload)
        self.assertNotIn("iptables -I INPUT 1 -p tcp --dport 22", payload)

    def test_persistent_payload_installs_owned_restore_hook(self):
        payload = module.make_payload(self.root_hash, persist=True)
        self.assertIn("/data/fiberhome-ssh/shadow", payload)
        self.assertIn("/data/fiberhome-ssh/restore.sh", payload)
        self.assertIn("uci add firewall include", payload)
        self.assertIn("uci commit firewall", payload)

    def test_restore_script_is_idempotent_and_lan_scoped(self):
        restore = module.make_restore_script()
        self.assertIn("umount /etc/shadow", restore)
        self.assertIn("mount --bind", restore)
        self.assertIn("listener_up()", restore)
        self.assertIn("iptables -C INPUT", restore)
        self.assertIn('-i "$LAN_IF" -d "$ROUTER_IP"', restore)

    def test_persistence_has_no_environment_specific_networking(self):
        payload = module.make_payload(self.root_hash, persist=True).lower()
        for marker in (
            "homewarp",
            "cloudflarewarp",
            "10.77.",
            "100.96.",
            "oracle",
            "adguard",
        ):
            self.assertNotIn(marker, payload)

    def test_shell_quote(self):
        self.assertEqual(module.shell_quote("a'b"), "'a'\"'\"'b'")


class CliTests(unittest.TestCase):
    def test_original_mode_remains_default(self):
        args = module.parse_args([])
        self.assertFalse(args.persist)
        self.assertFalse(args.change_password)
        self.assertFalse(args.regenerate_password)

    def test_persist_can_combine_with_password_change(self):
        args = module.parse_args(["--persist", "--change-password"])
        self.assertTrue(args.persist)
        self.assertTrue(args.change_password)

    def test_password_modes_are_mutually_exclusive(self):
        with redirect_stderr(StringIO()):
            with self.assertRaises(SystemExit):
                module.parse_args(["--change-password", "--regenerate-password"])


if __name__ == "__main__":
    unittest.main()
