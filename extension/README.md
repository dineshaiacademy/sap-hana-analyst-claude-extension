# SAP HANA Analyst: Claude Desktop extension

Ask Claude about your SAP HANA data. Built by [Dinesh AI Academy](https://dineshaiacademy.com).

- **Read-only.** Only one `SELECT` or `WITH` statement per call. Everything else is rejected.
- **34 tools:** list schemas, tables and views, describe and sample tables, run queries, read execution plans,
  find expensive queries, check dependencies and privileges.
- **Your credentials stay on your computer.** You enter them once at install. Nothing goes to Dinesh AI Academy.

## Install

1. Install **Python 3.11–3.14** with pip. Check with `python --version` on Windows or `python3 --version` on macOS and Linux.
2. Open Claude Desktop → **Settings → Extensions**, and drag in the `.mcpb` file for your computer
   (`windows`, `mac-arm` for Apple Silicon, `mac-intel`, or `linux`). Click **Install**.
3. Enter your HANA host, a **read-only** user and its password under **Configure** (every field is optional: you can
   also skip it, and Claude tells you what is missing the first time you ask).
4. Open a new chat and switch on **SAP HANA Analyst**. Ask: *"Test the connection, then list the tables."*

If something is wrong, Claude answers with the likely cause and the fix in plain words.

The first start downloads SAP's `hdbcli` driver once (needs internet). SAP's license terms apply to it.

## Safety

Use a database login that can only `SELECT`, such as `MCP_READER`. Never use an admin login.

## Support this project

If SAP HANA Analyst saved you time, you can [buy us a coffee via PayPal](https://www.paypal.com/ncp/payment/BY5NCR57JDUTC). Your support helps us fix bugs and test new releases.

## Licence

MIT: free for personal and commercial use. See `LICENSE` and `THIRD-PARTY-NOTICES.txt`.
SAP and SAP HANA are trademarks of SAP SE. Not affiliated with SAP SE or Anthropic.
Support: support@dineshaiacademy.com
