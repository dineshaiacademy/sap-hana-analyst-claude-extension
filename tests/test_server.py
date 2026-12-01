r"""Offline tests (no database needed). Run from the project root:

    .\.venv\Scripts\python.exe -m unittest discover tests -v

They cover what must never break: the read-only SQL guard, identifier quoting, the tool list, and the extension manifest.
"""
import asyncio
import hashlib
import io
import os
import re
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "sap-hana-analyst"))
sys.path.insert(0, str(ROOT / "setup"))

import build_mcpb  # noqa: E402
import hana_mcp_server as server  # noqa: E402
from mcp.server.mcpserver.exceptions import ToolError  # noqa: E402


class ReadOnlyGuard(unittest.TestCase):
    def test_accepts_one_select_or_with(self):
        for sql in ("SELECT 1 FROM DUMMY", "select * from t;", "  WITH a AS (SELECT 1 FROM DUMMY) SELECT * FROM a",
                    "/* note */ SELECT 1 FROM DUMMY", "-- note\nSELECT 1 FROM DUMMY"):
            with self.subTest(sql=sql):
                self.assertTrue(server._read_only_sql(sql).split()[0].upper() in ("SELECT", "WITH"))

    def test_rejects_everything_else(self):
        for sql in ("", "DELETE FROM t", "UPDATE t SET a = 1", "INSERT INTO t VALUES (1)", "DROP TABLE t",
                    "CREATE TABLE t (a INT)", "CALL p()", "GRANT SELECT ON t TO x", "TRUNCATE TABLE t",
                    "SELECT 1; DROP TABLE t", "SELECT 1;SELECT 2", "/* x */ DELETE FROM t", "-- x\nDROP TABLE t",
                    "EXPLAIN PLAN FOR SELECT 1 FROM DUMMY"):
            with self.subTest(sql=sql), self.assertRaises(ToolError):
                server._read_only_sql(sql)


class Identifiers(unittest.TestCase):
    def test_quote_doubles_quotes(self):
        self.assertEqual(server._quote('A"B'), '"A""B"')

    def test_obj_cannot_be_broken_out_of(self):
        ref = server._obj('T"; DROP TABLE X; --', "S")
        self.assertEqual(ref, '"S"."T""; DROP TABLE X; --"')

    def test_empty_name_is_refused(self):
        with self.assertRaises(ToolError):
            server._name("  ", "table")


class Tools(unittest.TestCase):
    def test_tool_list(self):
        tools = asyncio.run(server.mcp.list_tools())
        names = [t.name for t in tools]
        self.assertEqual(len(names), 34)
        self.assertEqual(len(names), len(set(names)), "duplicate tool name")
        self.assertTrue(all((t.description or "").strip() for t in tools), "a tool has no description")


class ExtensionManifest(unittest.TestCase):
    def setUp(self):
        self.tools = [{"name": "t", "description": "d"}]

    def test_every_platform_manifest(self):
        for target, (platform, _, command) in build_mcpb.TARGETS.items():
            with self.subTest(target=target):
                m = build_mcpb.manifest(platform, command, self.tools)
                self.assertTrue(m["user_config"]["password"]["sensitive"])
                self.assertEqual(m["license"], "MIT")
                self.assertTrue(m["privacy_policies"][0].startswith("https://"))
                self.assertEqual(m["compatibility"]["platforms"], [platform])
                self.assertFalse(any(f.get("required") for f in m["user_config"].values()),
                                 "a required field disables Install until it is filled in")
                self.assertEqual(m["user_config"]["port"]["type"], "number")
                self.assertEqual(m["user_config"]["validate_cert"]["type"], "boolean")
                self.assertEqual(m["server"]["entry_point"], "server/launch.py")
                self.assertEqual(m["compatibility"]["runtimes"]["python"], ">=3.11")
                self.assertNotIn("HANA_PASSWORD=", str(m))  # the password is a ${user_config...} reference only

    def test_hdbcli_pin_matches_requirements(self):
        pin = re.search(r'HDBCLI_PIN = "([^"]+)"', build_mcpb.SERVER.read_text(encoding="utf-8")).group(1)
        self.assertIn(pin, (ROOT / "requirements.txt").read_text(encoding="utf-8"))


HANA_ENV = {k: "" for k in server._HANA_KEYS}


def _env(**kw):
    """A clean HANA_* environment with the given values, restored afterwards."""
    return mock.patch.dict(os.environ, {**HANA_ENV, **kw})


class SettingsCleanup(unittest.TestCase):
    def test_blank_and_unfilled_placeholders_count_as_not_set(self):
        with _env(HANA_HOST="${user_config.host}", HANA_USER="   ", HANA_PASSWORD="", HANA_PORT=""):
            server._clean_env()
            self.assertEqual(server._missing_settings(), ["the HANA host", "the user name", "the password"])

    def test_quotes_and_spaces_are_dropped_but_not_from_the_password(self):
        with _env(HANA_HOST=' "abc.hanacloud.ondemand.com" ', HANA_USER="'MCP_READER'", HANA_PASSWORD=" p w "):
            server._clean_env()
            self.assertEqual(os.environ["HANA_HOST"], "abc.hanacloud.ondemand.com")
            self.assertEqual(os.environ["HANA_USER"], "MCP_READER")
            self.assertEqual(os.environ["HANA_PASSWORD"], " p w ")

    def test_pasted_url_becomes_host_and_port(self):
        with _env(HANA_HOST="https://abc.hanacloud.ondemand.com:443/sql?x=1"):
            server._clean_env()
            self.assertEqual((os.environ["HANA_HOST"], os.environ["HANA_PORT"]), ("abc.hanacloud.ondemand.com", "443"))

    def test_ipv6_host_is_left_alone(self):
        with _env(HANA_HOST="::1"):
            server._clean_env()
            self.assertEqual(os.environ["HANA_HOST"], "::1")

    def test_flags(self):
        for text, want in (("true", True), ("TRUE", True), ("yes", True), ("1", True), ("false", False), ("No", False),
                           ("0", False), ("off", False), ("maybe", True), ("", True)):
            with self.subTest(text=text), _env(HANA_ENCRYPT=text):
                self.assertEqual(server._flag("HANA_ENCRYPT"), want)

    def test_port(self):
        for raw, want in (("443", 443), ("443.0", 443), ("39041", 39041)):
            with self.subTest(raw=raw), _env(HANA_PORT=raw):
                self.assertEqual(server._port(), want)
        for raw in ("abc", "0", "70000", "-5"):
            with self.subTest(raw=raw), _env(HANA_PORT=raw), self.assertRaises(ToolError):
                server._port()


class GuidedErrors(unittest.TestCase):
    def test_not_set_up_yet_tells_what_to_do(self):
        with _env(), self.assertRaises(ToolError) as cm:
            server._connect()
        msg = str(cm.exception)
        self.assertIn("not set up yet", msg)
        self.assertIn("the HANA host, the user name, the password", msg)

    def test_real_driver_errors_get_a_cause_and_a_fix(self):
        cases = {
            "(-10709, 'Connection failed (RTE:[200121] Invalid connect reply (received HTTP response, not SAP HANA): "
            "HTTP 400 : Bad request (1.2.3.4:60128 -> x.hanacloud.ondemand.com:443))')": "instance is stopped",
            "(-10709, 'Connection failed (RTE:[89013] Socket closed by peer {127.0.0.1:51353 -> 127.0.0.1:39041})')":
                "still starting",
            "(10, 'authentication failed')": "user name or password was rejected",
            "(-10709, 'Connection failed (RTE:[89006] System call connect failed, rc=10061: No connection could be "
            "made because the target machine actively refused it)')": "Nothing is listening",
            "(-10709, 'SSL certificate validation failed: certificate verify failed')": "Validate TLS certificate",
            "(-10709, 'Cannot resolve host name abc rc=-2: Name or service not known')": "host name can't be found",
            "(-10709, 'Connection failed (RTE:[89001] timed out')": "allowed list",
            "(414, 'user is locked; try again later')": "locked or deactivated",
            "(362, 'invalid schema name: NOPE')": "default schema does not exist",
        }
        for text, expect in cases.items():
            with self.subTest(expect=expect):
                msg = server._explain_connect_error(text, "h", 1)
                self.assertIn(expect, msg)
                self.assertIn("Details:", msg)

    def test_unknown_error_still_gives_next_steps(self):
        msg = server._explain_connect_error("something new", "h", 443)
        self.assertIn("Check the host, port, user name and password", msg)
        self.assertIn("something new", msg)


class VersionSplit(unittest.TestCase):
    def test_identical_packages_are_shared_and_different_ones_stay_per_version(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            versions = {}
            for v, so in (("3.11", "a.so"), ("3.12", "b.so")):
                d = t / f"p{v}"
                (d / "pure").mkdir(parents=True)
                (d / "pure" / "__init__.py").write_text("x = 1")
                (d / "compiled").mkdir()
                (d / "compiled" / so).write_text(v)
                versions[v] = d
            out = t / "server"
            out.mkdir()
            build_mcpb.split_libs(versions, out)
            self.assertTrue((out / "lib" / "pure" / "__init__.py").exists())
            self.assertFalse((out / "lib-3.11" / "pure").exists())
            self.assertTrue((out / "lib-3.11" / "compiled" / "a.so").exists())
            self.assertTrue((out / "lib-3.12" / "compiled" / "b.so").exists())
            self.assertFalse((out / "lib" / "compiled").exists())


class ReleaseArchive(unittest.TestCase):
    def test_failed_target_can_be_retried_without_replacing_other_versions_or_targets(self):
        def make_bundle(uv, target, tools, bundle_hdbcli, stage, out):
            if target == "linux" and fail_linux:
                raise subprocess.CalledProcessError(1, [uv])
            out.write_bytes(target.encode())

        with tempfile.TemporaryDirectory() as directory, redirect_stdout(io.StringIO()):
            dist = Path(directory)
            old_release = dist / "1.0.0"
            old_release.mkdir()
            old_bundle = old_release / "older.mcpb"
            old_bundle.write_bytes(b"older bundle")
            release = dist / build_mcpb.VERSION
            argv = ["build_mcpb.py", "windows", "linux"]
            with (mock.patch.object(build_mcpb, "DIST", dist),
                  mock.patch.object(sys, "argv", argv),
                  mock.patch.object(build_mcpb, "read_tools", return_value=[]),
                  mock.patch.object(build_mcpb, "build", side_effect=make_bundle) as build):
                fail_linux = True
                with self.assertRaisesRegex(SystemExit, "could not build linux"):
                    build_mcpb.main("uv")
                self.assertFalse((release / ".build.lock").exists())
                windows = release / f"sap-hana-analyst-{build_mcpb.VERSION}-windows.mcpb"
                self.assertEqual(windows.read_bytes(), b"windows")

                fail_linux = False
                build.reset_mock()
                build_mcpb.main("uv")
                self.assertEqual([call.args[1] for call in build.call_args_list], ["linux"])
                self.assertEqual(old_bundle.read_bytes(), b"older bundle")
                self.assertEqual(windows.read_bytes(), b"windows")
                expected = [f"{hashlib.sha256(bundle.read_bytes()).hexdigest()}  {bundle.name}"
                            for bundle in sorted(release.glob("*.mcpb"))]
                self.assertEqual((release / "SHA256SUMS.txt").read_text().splitlines(), expected)

                windows.write_bytes(b"corrupt")
                build.reset_mock()
                with self.assertRaisesRegex(SystemExit, "archive does not match"):
                    build_mcpb.main("uv")
                build.assert_not_called()


if __name__ == "__main__":
    unittest.main()
