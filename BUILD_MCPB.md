# Build `.mcpb` files for all supported platforms

Install Python 3.12 with `pip` and `venv`, then open a terminal in the repository root. Run the commands for your build computer.

## Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install uv
$env:Path = "$(Join-Path $PWD '.venv\Scripts');$env:Path"
uv pip install --python .\.venv\Scripts\python.exe -r .\requirements.txt
.\.venv\Scripts\python.exe .\setup\build_mcpb.py
```

## macOS or Linux terminal

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install uv
export PATH="$PWD/.venv/bin:$PATH"
uv pip install --python .venv/bin/python -r requirements.txt
.venv/bin/python setup/build_mcpb.py
```

## Find the bundles

Open `dist/<version>/` and choose the file for your target platform.

| Platform | Bundle filename |
| --- | --- |
| Windows x64 | `sap-hana-analyst-<version>-windows.mcpb` |
| macOS Apple Silicon | `sap-hana-analyst-<version>-mac-arm.mcpb` |
| macOS Intel | `sap-hana-analyst-<version>-mac-intel.mcpb` |
| Linux x64 | `sap-hana-analyst-<version>-linux.mcpb` |
