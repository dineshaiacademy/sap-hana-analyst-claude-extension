# /// script
# requires-python = ">=3.11,<3.15"
# dependencies = []
# ///
"""Build and archive the Claude Desktop extension (.mcpb) from any supported build host.

Run from the project root:
  uv run setup/build_mcpb.py                   all four bundles
  uv run setup/build_mcpb.py windows mac-arm   only those
  uv run setup/build_mcpb.py --bundle-hdbcli   also embed SAP's hdbcli (see below)
Outputs are archived by version in dist/<version>/ alongside SHA256SUMS.txt.

How it works
  * uv downloads each target OS's compiled packages (--python-platform), so no Mac or Linux machine is needed.
    pip alone can't: it applies the host's Windows-only dependencies to every target.
  * One bundle works on every Python in PY_VERSIONS. The packages are fetched for each version; a package that is
    identical for all of them is stored once in server/lib, the others in server/lib-3.X. server/launch.py picks the
    folders that match the user's Python, so nobody has to install one exact version.
  * The tool list in the manifest is read from the server itself, so it can never drift from the code.
  * Every build is checked before it is archived (required files, icon size, no secrets, every Python version present).
    An existing bundle for the same version and target is reused after its checksum is verified.

hdbcli (SAP's driver) is under the SAP Developer License Agreement, not an open-source license. By default it is NOT
put into the bundle: the server installs it from PyPI on first start, so each user accepts SAP's terms themselves.
Use --bundle-hdbcli only for people whose right to receive it from you you have confirmed.

No .env and no passwords go into a bundle: each user types their own HANA login into Desktop's install form, and every
field is optional, so Install is never blocked: the server walks the user through anything that is missing.
"""
import hashlib
import importlib.metadata as md
import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERVER = ROOT / "sap-hana-analyst" / "hana_mcp_server.py"
EXT = ROOT / "extension"
DIST = ROOT / "dist"
REQUIREMENTS = ROOT / "requirements.txt"
PY_VERSIONS = ["3.11", "3.12", "3.13", "3.14"]  # 3.10 is end of life

# target -> (manifest platform, uv --python-platform, the Python command Desktop runs)
TARGETS = {
    "windows": ("win32", "x86_64-pc-windows-msvc", "python"),
    "mac-arm": ("darwin", "aarch64-apple-darwin", "python3"),
    "mac-intel": ("darwin", "x86_64-apple-darwin", "python3"),
    "linux": ("linux", "x86_64-manylinux2014", "python3"),
}

# Brand and contact (public, from https://dineshaiacademy.com)
HOMEPAGE = "https://dineshaiacademy.com"
SUPPORT = "mailto:support@dineshaiacademy.com"
COFFEE_URL = "https://www.paypal.com/ncp/payment/BY5NCR57JDUTC"
PRIVACY = "https://dineshaiacademy.com/privacy-policy.html"
AUTHOR = {"name": "Dinesh AI Academy", "email": "support@dineshaiacademy.com", "url": HOMEPAGE}
KEYWORDS = ["sap", "sap-hana", "hana", "database", "sql", "analytics", "read-only", "mcp"]
FIXED_TIME = (2026, 1, 1, 0, 0, 0)  # zip timestamp: makes builds reproducible
SECRET_NAMES = (".env", "secrets", ".pem", ".key", "password")

m = re.search(r'^[ \t]+version[ \t]*=[ \t]*"(\d+\.\d+\.\d+)"', SERVER.read_text(encoding="utf-8"), re.M)
VERSION = m.group(1) if m else sys.exit("Cannot find version= in hana_mcp_server.py")


def die(msg: str) -> None:
    sys.exit(f"BUILD STOPPED: {msg}")


def read_tools(uv: str) -> list[dict]:
    """Ask the server which tools it has (name + first line of the description)."""
    code = ("import asyncio, json, sys; sys.path.insert(0, sys.argv[1]); import hana_mcp_server as s; "
            "print(json.dumps([{'name': t.name, 'description': (t.description or '').strip().splitlines()[0]} "
            "for t in asyncio.run(s.mcp.list_tools())]))")
    out = subprocess.run(
        [uv, "run", "--no-project", "--python", sys.executable, "--with-requirements", str(REQUIREMENTS),
         "python", "-c", code, str(SERVER.parent)],
        capture_output=True, text=True, encoding="utf-8",
    )
    if out.returncode:
        die(f"could not read the tool list from the server:\n{out.stderr[-600:]}")
    tools = json.loads(out.stdout.strip().splitlines()[-1])
    if not tools:
        die("the server reports no tools")
    return tools


def field(kind: str, title: str, desc: str, **kw) -> dict:
    """Every field is optional: Install is never blocked, and the server guides the user if something is missing."""
    return {"type": kind, "title": title, "description": desc, "required": False, **kw}


def manifest(platform: str, command: str, tools: list[dict]) -> dict:
    return {
        "manifest_version": "0.3",
        "name": "sap-hana-analyst",
        "display_name": "SAP HANA Analyst",
        "version": VERSION,
        "description": f"Ask Claude about your SAP HANA data. {len(tools)} read-only tools: explore schemas, "
                       "describe tables and run SELECT queries.",
        "long_description": (
            "**SAP HANA Analyst** lets Claude explore and analyse your SAP HANA database: find schemas, tables, views "
            "and columns, read table structure and DDL, sample data, run SELECT queries, read execution plans and "
            "check dependencies and privileges.\n\n"
            "**Read-only by design.** The server accepts a single SELECT or WITH statement and rejects everything "
            "else. Connect it with a database user that can only SELECT: it is your strongest safeguard.\n\n"
            "**Guided setup.** Install, then enter your HANA host, a read-only user and its password under Configure. "
            "Skip it for now and Claude will tell you exactly what is missing the first time you ask. If a connection "
            "fails, you get the likely cause and the fix in plain words.\n\n"
            "**Your credentials stay with you.** Claude Desktop keeps them and passes them to the local server. "
            "Nothing is sent to Dinesh AI Academy. The server talks only to the HANA host you enter.\n\n"
            "Needs Python 3.11 to 3.14 with pip on this computer. The first start downloads SAP's `hdbcli` "
            "driver once (SAP Developer License Agreement).\n\n"
            "Built by Dinesh AI Academy. MIT licensed: free for personal and commercial use.\n\n"
            f"If SAP HANA Analyst saved you time, you can [buy us a coffee via PayPal]({COFFEE_URL}). "
            "Your support helps us fix bugs and test new releases."),
        "author": AUTHOR,
        "homepage": HOMEPAGE,
        "documentation": HOMEPAGE,
        "support": SUPPORT,
        "privacy_policies": [PRIVACY],
        "license": "MIT",
        "keywords": KEYWORDS,
        "icon": "icon.png",
        "server": {
            "type": "python",
            "entry_point": "server/launch.py",
            "mcp_config": {
                "command": command,
                "args": ["${__dirname}/server/launch.py"],
                "env": {
                    "HANA_HOST": "${user_config.host}", "HANA_PORT": "${user_config.port}",
                    "HANA_USER": "${user_config.user}", "HANA_PASSWORD": "${user_config.password}",
                    "HANA_SCHEMA": "${user_config.schema}",
                    "HANA_ENCRYPT": "${user_config.encrypt}", "HANA_VALIDATE_CERT": "${user_config.validate_cert}",
                },
            },
        },
        "tools": tools,
        "tools_generated": False,
        "user_config": {
            "host": field("string", "HANA host (SQL endpoint)",
                          "e.g. xxxx.hna0.prod-us10.hanacloud.ondemand.com, or localhost. Leave blank for now and "
                          "Claude will guide you."),
            "port": field("number", "HANA port", "443 for HANA Cloud, 39041 for HANA Express.",
                          default=443, min=1, max=65535),
            "user": field("string", "Read-only user",
                          "A login that can only SELECT, such as MCP_READER. Never an admin user."),
            "password": field("string", "Password", "Kept by Claude Desktop. Never written into the extension file.",
                              sensitive=True),
            "schema": field("string", "Default schema", "The schema Claude works in, e.g. RETAIL. Optional."),
            "encrypt": field("boolean", "Use TLS encryption", "Keep on for HANA Cloud and almost every system.",
                             default=True),
            "validate_cert": field("boolean", "Validate TLS certificate",
                                   "Keep on for HANA Cloud. Turn off only for HANA Express (self-signed certificate).",
                                   default=True),
        },
        "compatibility": {"platforms": [platform], "runtimes": {"python": ">=3.11"}},
    }


def notices(lib_dirs: list[Path], bundled_hdbcli: bool) -> str:
    """THIRD-PARTY-NOTICES.txt for the bundle: every package inside it, its version and license."""
    found = {}
    for d in md.distributions(path=[str(p) for p in lib_dirs]):
        meta = d.metadata
        lic = meta.get("License-Expression") or (meta.get("License") or "").splitlines()[0:1] or [""]
        lic = lic if isinstance(lic, str) else lic[0]
        if not lic or len(lic) > 60:  # long License fields hold the whole text: use the classifier instead
            lic = next((c.split("::")[-1].strip() for c in meta.get_all("Classifier", []) if "License ::" in c),
                       "see the package's own license file")
        found[(meta["Name"].lower(), meta["Version"])] = f"{meta['Name']:<28} {meta['Version']:<12} {lic}"
    head = ("Third-party software in this extension\n"
            "======================================\n"
            "Each package keeps its own license; its license file is in server/lib*/<package>.dist-info/.\n"
            "The extension's own code is MIT licensed (see LICENSE).\n\n")
    sap = ("\nSAP hdbcli 2.30.27 is bundled in this file under the SAP Developer License Agreement.\n"
           if bundled_hdbcli else
           "\nSAP's hdbcli driver is NOT part of this file. On first start it is downloaded from PyPI, under the SAP\n"
           "Developer License Agreement, which the user accepts by running the extension. SAP and SAP HANA are\n"
           "trademarks of SAP SE; this extension is not affiliated with SAP SE or Anthropic.\n")
    return head + "\n".join(found[k] for k in sorted(found)) + "\n" + sap


def png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        die(f"{path.name} is not a PNG")
    return struct.unpack(">II", data[16:24])


def check(work: Path, mf: dict, bundle_hdbcli: bool) -> None:
    """Refuse to ship a bundle that is incomplete or contains something it must not."""
    for need in ("manifest.json", "LICENSE", "README.md", "THIRD-PARTY-NOTICES.txt", "icon.png",
                 "server/hana_mcp_server.py", "server/launch.py"):
        if not (work / need).exists():
            die(f"{need} is missing from the bundle")
    for v in PY_VERSIONS:
        if not (work / "server" / f"lib-{v}").is_dir():
            die(f"server/lib-{v} is missing: Python {v} would not start")
    if png_size(work / "icon.png") != (512, 512):
        die("icon.png must be 512x512")
    for key in ("name", "version", "description", "author", "license", "icon", "tools", "user_config",
                "privacy_policies"):
        if not mf.get(key):
            die(f"manifest field '{key}' is empty")
    if not mf["user_config"]["password"].get("sensitive"):
        die("the password field must be marked sensitive")
    if any(f.get("required") for f in mf["user_config"].values()):
        die("a user_config field is required: that disables the Install button until it is filled in")
    for f in work.rglob("*"):
        low = f.relative_to(work).as_posix().lower()
        if f.is_file() and "/lib" not in low and any(s in low for s in SECRET_NAMES):
            die(f"{low} looks like a secret and must not be in the bundle")
    has_hdbcli = any((work / "server").rglob("pyhdbcli*"))
    if has_hdbcli != bundle_hdbcli:
        die(f"hdbcli bundled={has_hdbcli}, expected {bundle_hdbcli}")
    pin = re.search(r'HDBCLI_PIN = "([^"]+)"', SERVER.read_text(encoding="utf-8"))
    req = re.search(r"^(hdbcli==[\d.]+)", REQUIREMENTS.read_text(encoding="utf-8"), re.M)
    if not (pin and req and pin.group(1) == req.group(1)):
        die("HDBCLI_PIN in hana_mcp_server.py must equal the hdbcli pin in requirements.txt")


def tree_hash(path: Path) -> str:
    h = hashlib.sha256()
    for f in ([path] if path.is_file() else sorted(p for p in path.rglob("*") if p.is_file())):
        h.update(f.relative_to(path.parent).as_posix().encode())
        h.update(f.read_bytes())
    return h.hexdigest()


def split_libs(per_version: dict[str, Path], server: Path) -> None:
    """Top-level packages identical for every Python version go once into server/lib; the rest (the compiled ones)
    go into server/lib-<version>. Splitting is per package, never inside one, so imports stay intact."""
    (server / "lib").mkdir()
    for v in per_version:
        (server / f"lib-{v}").mkdir()
    names = sorted({e.name for d in per_version.values() for e in d.iterdir()})
    for name in names:
        have = {v: d / name for v, d in per_version.items() if (d / name).exists()}
        same = len(have) == len(per_version) and len({tree_hash(p) for p in have.values()}) == 1
        for v, src in (have if not same else {"common": next(iter(have.values()))}).items():
            dst = server / ("lib" if v == "common" else f"lib-{v}") / name
            shutil.copytree(src, dst) if src.is_dir() else shutil.copy2(src, dst)


def build(uv: str, target: str, tools: list[dict], bundle_hdbcli: bool, stage: Path, out: Path) -> None:
    platform, uv_platform, command = TARGETS[target]
    work = stage / target
    (work / "server").mkdir(parents=True)
    shutil.copy2(SERVER, work / "server" / SERVER.name)
    shutil.copy2(EXT / "launch.py", work / "server" / "launch.py")
    for src, dst in ((ROOT / "LICENSE", "LICENSE"), (EXT / "README.md", "README.md"), (EXT / "icon.png", "icon.png")):
        shutil.copy2(src, work / dst)

    reqs = [ln.strip() for ln in REQUIREMENTS.read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.startswith("#") and (bundle_hdbcli or not ln.lower().startswith("hdbcli"))]
    req_file = work / "requirements.bundle.txt"
    req_file.write_text("\n".join(reqs) + "\n", encoding="utf-8")
    per_version = {}
    for v in PY_VERSIONS:
        target_dir = work / f"_pkgs-{v}"
        subprocess.run([uv, "pip", "install", "--quiet", "--no-compile", "--only-binary", ":all:",
                        "--python-platform", uv_platform, "--python-version", v,
                        "-r", str(req_file), "--target", str(target_dir)], check=True)
        per_version[v] = target_dir
    req_file.unlink()
    split_libs(per_version, work / "server")
    for d in per_version.values():
        shutil.rmtree(d)

    mf = manifest(platform, command, tools)
    (work / "manifest.json").write_text(json.dumps(mf, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lib_dirs = [work / "server" / n for n in ["lib", *(f"lib-{v}" for v in PY_VERSIONS)]]
    (work / "THIRD-PARTY-NOTICES.txt").write_text(notices(lib_dirs, bundle_hdbcli), encoding="utf-8")
    check(work, mf, bundle_hdbcli)

    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted(work.rglob("*")):
            if f.is_file() and "__pycache__" not in f.parts:
                info = zipfile.ZipInfo(f.relative_to(work).as_posix(), FIXED_TIME)
                info.compress_type, info.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
                z.writestr(info, f.read_bytes())
    shutil.rmtree(work)


def archive_checksums(release: Path) -> dict[str, str]:
    """Verify previously archived bundles before reusing or adding to a release."""
    index = release / "SHA256SUMS.txt"
    actual = {}
    for bundle in sorted(release.glob("*.mcpb")):
        with bundle.open("rb") as contents:
            actual[bundle.name] = hashlib.file_digest(contents, "sha256").hexdigest()
    expected = [f"{digest}  {name}" for name, digest in actual.items()]
    if (index.exists() or actual) and (not index.is_file() or index.read_text(encoding="utf-8").splitlines() != expected):
        die(f"archive does not match {index}. Restore the original bundles and checksums before rebuilding.")
    return actual


def build_release(uv: str, release: Path, wanted: list[str], bundle_hdbcli: bool) -> None:
    checksums = archive_checksums(release)
    variant = "-with-hdbcli" if bundle_hdbcli else ""
    planned = {target: f"sap-hana-analyst-{VERSION}-{target}{variant}.mcpb" for target in wanted}
    missing = {target: name for target, name in planned.items() if name not in checksums}
    for name in planned.values():
        if name in checksums:
            print(f"Already archived and verified: {release / name}")
    if not missing:
        return

    tools = read_tools(uv)
    print(f"Building version {VERSION} with {len(tools)} tools for Python {', '.join(PY_VERSIONS)}")
    failures = []
    with tempfile.TemporaryDirectory(prefix=".build-", dir=release) as directory:
        stage = Path(directory)
        for target, name in missing.items():
            print(f"Building {target} ...", flush=True)
            out = stage / name
            try:
                build(uv, target, tools, bundle_hdbcli, stage, out)
            except subprocess.CalledProcessError:
                failures.append(target)
                continue
            with out.open("rb") as contents:
                checksums[name] = hashlib.file_digest(contents, "sha256").hexdigest()
            index = stage / "SHA256SUMS.txt"
            index.write_text("".join(f"{checksums[key]}  {key}\n" for key in sorted(checksums)), encoding="utf-8")
            archived = release / name
            out.replace(archived)
            try:
                index.replace(release / index.name)
            except OSError:
                archived.replace(out)
                raise
            print(f"Archived {release / name}", flush=True)
    if failures:
        die(f"could not build {', '.join(failures)}")


def main(uv: str) -> None:
    flags = {a for a in sys.argv[1:] if a.startswith("--")}
    wanted = [a for a in sys.argv[1:] if not a.startswith("--")] or list(TARGETS)
    unknown = [t for t in wanted if t not in TARGETS] + sorted(flags - {"--bundle-hdbcli"})
    if unknown:
        sys.exit(f"Unknown: {', '.join(unknown)}. Targets: {', '.join(TARGETS)}. Flag: --bundle-hdbcli")
    bundle_hdbcli = "--bundle-hdbcli" in flags
    release = DIST / VERSION
    release.mkdir(parents=True, exist_ok=True)
    lock = release / ".build.lock"
    try:
        lock.touch(exist_ok=False)
    except FileExistsError:
        die(f"a build already holds {lock}. Remove the lock only if that build has stopped.")
    try:
        build_release(uv, release, wanted, bundle_hdbcli)
    finally:
        lock.unlink()


if __name__ == "__main__":
    uv_executable = shutil.which("uv") or sys.exit("Install uv: https://docs.astral.sh/uv/getting-started/installation/")
    main(uv_executable)
