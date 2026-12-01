<div align="center">

<img src="assets/banner.svg" width="100%" alt="SAP HANA Analyst — Claude Desktop Extension by Dinesh AI Academy" />

<br/>

<a href="https://github.com/dineshaiacademy/sap-hana-analyst-claude-extension/releases/latest"><img src="https://img.shields.io/github/v/release/dineshaiacademy/sap-hana-analyst-claude-extension?style=for-the-badge&label=Latest%20release&color=F59E0B&labelColor=10233F" alt="Latest release" /></a>
<img src="https://img.shields.io/badge/Claude%20Desktop-Extension-10233F?style=for-the-badge&logo=anthropic&logoColor=FBBF24" alt="Claude Desktop extension" />
<img src="https://img.shields.io/badge/Protocol-MCP-10233F?style=for-the-badge&logo=modelcontextprotocol&logoColor=FBBF24" alt="MCP" />
<img src="https://img.shields.io/badge/Database-SAP%20HANA-10233F?style=for-the-badge&logo=sap&logoColor=FBBF24" alt="SAP HANA" />
<a href="LICENSE"><img src="https://img.shields.io/badge/License-Proprietary-10233F?style=for-the-badge" alt="License: Proprietary" /></a>

</div>

<br/>

## Overview

**SAP HANA Analyst** is a Claude Desktop extension (MCP) that lets you explore and analyse data in **SAP HANA** by simply asking Claude.
Install it with one click, enter your own SAP HANA connection details, and start asking questions about your schemas, tables and business figures.

> No servers to host and no config files to edit — the extension runs locally inside Claude Desktop and connects with **your** credentials.

<br/>

## Features

- 🔌 **One-click install** — packaged as a Claude Desktop extension (`.mcpb`)
- 🔐 **Your credentials, your access** — connects with the SAP HANA user you provide, so it only sees what that user is allowed to see
- 🗂️ **Explore the database** — browse schemas, tables and columns in plain English
- 📊 **Ask business questions** — sales, finance and other figures straight from HANA
- 🧠 **Understand SQL** — have queries explained, checked and tuned
- 🏢 **Built for teams** — every analyst connects with their own login

<br/>

## Installation

1. Download the latest **`.mcpb`** file from **[Releases](https://github.com/dineshaiacademy/sap-hana-analyst-claude-extension/releases/latest)**.
2. Open **Claude Desktop** → **Settings** → **Extensions**.
3. Drag the `.mcpb` file into the window (or double-click it) and choose **Install**.
4. Enter your SAP HANA connection details when prompted:

   | Setting | Example |
   |---|---|
   | Host | `your-hana-host.example.com` |
   | Port | `443` / `30015` |
   | User | `ANALYST_USER` |
   | Password | •••••••• |

5. Enable the extension and start a new chat — try *"What schemas can I access in HANA?"*

> **Requirements:** the latest Claude Desktop (macOS or Windows) and network access to your SAP HANA instance.

<br/>

## Security

- Credentials are entered in Claude Desktop's extension settings and stay on **your machine** — they are never sent to Dinesh AI Academy.
- We recommend a **dedicated, read-only SAP HANA user** with access limited to the schemas you want to analyse.
- Found a vulnerability? Please report it privately — see **[SECURITY.md](SECURITY.md)**.

<br/>

## Support

- 🐞 **Bugs & feature requests:** open an [issue](https://github.com/dineshaiacademy/sap-hana-analyst-claude-extension/issues)
- 🏢 **Enterprise rollout, training & custom versions:** [support@dineshaiacademy.com](mailto:support@dineshaiacademy.com)
- 🌐 **Website:** [dineshaiacademy.com](https://dineshaiacademy.com)

<br/>

## License

Copyright © 2026 **Dinesh AI Academy**. All rights reserved.
You may install and use the released extension; copying, modifying or redistributing the source code requires written permission. See **[LICENSE](LICENSE)**.

<sub>SAP and SAP HANA are trademarks or registered trademarks of SAP SE. Claude is a trademark of Anthropic. This project is independent and not affiliated with or endorsed by SAP SE or Anthropic.</sub>

<div align="center">
<br/>
<a href="https://dineshaiacademy.com"><img src="https://img.shields.io/badge/Built%20by-Dinesh%20AI%20Academy-F59E0B?style=for-the-badge&labelColor=10233F" alt="Built by Dinesh AI Academy" /></a>
</div>
