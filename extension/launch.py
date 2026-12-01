"""Starts the SAP HANA Analyst server inside the Claude Desktop extension, on whichever supported Python this
computer has. The extension ships compiled packages for several Python versions in server/lib-3.X folders and the
packages that are the same for every version in server/lib; this picks the right ones, then runs the server.
Standard library only, so it works before any package is importable.
"""
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SERVER = HERE / "hana_mcp_server.py"
TAG = f"{sys.version_info.major}.{sys.version_info.minor}"
SUPPORTED = sorted(p.name[len("lib-"):] for p in HERE.glob("lib-3.*") if p.is_dir())

if not (HERE / f"lib-{TAG}").is_dir():
    sys.exit(
        f"SAP HANA Analyst supports Python {', '.join(SUPPORTED) or '3.11 to 3.14'}, but this computer's Python is "
        f"{TAG} ({sys.executable}). Install Python 3.12 from https://www.python.org/downloads/ (tick 'Add python.exe "
        "to PATH'), then quit Claude Desktop from the tray icon and open it again.")

# The version's own packages first, then the shared ones (and SAP's hdbcli, which is installed there on first start).
sys.path.insert(0, str(HERE / "lib"))
sys.path.insert(0, str(HERE / f"lib-{TAG}"))

# pywin32 (needed by the MCP SDK on Windows) normally finds its own folders through a .pth file, which a plain library
# folder does not process. Do what that file does: add its folders, then let its bootstrap register the DLL folder.
if sys.platform == "win32":
    for sub in ("win32", "win32/lib", "Pythonwin"):
        if (HERE / f"lib-{TAG}" / sub).is_dir():
            sys.path.append(str(HERE / f"lib-{TAG}" / sub))
    try:
        import pywin32_bootstrap  # noqa: F401
    except ImportError:
        pass

sys.argv[0] = str(SERVER)
runpy.run_path(str(SERVER), run_name="__main__")
