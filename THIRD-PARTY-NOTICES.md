# Third-party software

The extension's own code is under the [MIT License](LICENSE). Its Python dependencies retain their own licenses.

| Component | Version | License |
|---|---|---|
| [MCP Python SDK](https://pypi.org/project/mcp/) | 2.3.0 | MIT |
| [SAP HANA client for Python](https://pypi.org/project/hdbcli/) | 2.30.27 | SAP Developer License Agreement |
| [Python](https://www.python.org/) | 3.11 to 3.14 | PSF License |

Each bundle includes `THIRD-PARTY-NOTICES.txt` with the versions and licenses of the packages it contains. You can find each packaged dependency's license in its metadata under `server/lib*`.

The default bundle downloads SAP's `hdbcli` driver on first launch. SAP's license terms apply. Use the builder's `--bundle-hdbcli` option only if you have permission to redistribute the driver.

SAP and SAP HANA are trademarks of SAP SE.
