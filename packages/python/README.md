# NotebookLM MCP Server

[![MCP Compatible](https://img.shields.io/badge/MCP-Compatible-green.svg)](https://modelcontextprotocol.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

> **🔒 Safe Mode**: This tool does NOT support deleting notebooks, sources, or audio. Read and create operations only.

A production-ready [Model Context Protocol (MCP)](https://modelcontextprotocol.io/) server for automating Google NotebookLM. Query your notebooks, add sources, and check audio overviews—all from your AI assistant.

---

## Installation

Choose your preferred platform:

### Node.js (npx)

```bash
npx notebooklm-mcp auth     # One-time login
npx notebooklm-mcp run      # Start server
```

### Python (uvx)

```bash
uvx notebooklm-mcp auth     # One-time login  
uvx notebooklm-mcp run      # Start server
```

### From GitHub

```bash
# Node.js
npm install -g git+https://github.com/YOUR_USERNAME/notebooklm-mcp.git#packages/node

# Python
pip install git+https://github.com/YOUR_USERNAME/notebooklm-mcp.git#subdirectory=packages/python
```

---

## Quick Start

### Step 1: Authenticate (One-Time)

```bash
notebooklm-mcp auth
```

A browser opens. Log in to Google, wait for NotebookLM to load, press Enter. Takes ~1 minute.

### Step 2: Configure Your AI Client

#### Claude Desktop

Add to `~/.config/claude/claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "notebooklm": {
      "command": "npx",
      "args": ["-y", "notebooklm-mcp", "run"]
    }
  }
}
```

#### Antigravity

Add to `~/.gemini/antigravity/mcp_config.json`:

```json
{
  "mcpServers": {
    "notebooklm": {
      "command": "npx",
      "args": ["-y", "notebooklm-mcp", "run"]
    }
  }
}
```

#### Using Python Version

```json
{
  "mcpServers": {
    "notebooklm": {
      "command": "uvx",
      "args": ["notebooklm-mcp", "run"]
    }
  }
}
```

---

## Features

| Feature | Tool Name | Description |
|---------|-----------|-------------|
| 📚 **List Notebooks** | `list_notebooks` | Get all notebooks in your account |
| 💬 **Query Notebooks** | `ask_notebook` | Ask questions, get AI responses with citations |
| 🔗 **Add Sources** | `add_source_to_notebook` | Add URL/website sources |
| 🎧 **Audio Overview** | `check_audio_overview` | Check if audio overview exists |

### Example Prompts

```
"List my NotebookLM notebooks"

"Ask my Physics notebook: What is quantum entanglement?"

"Add this YouTube video to my Research notebook: https://youtube.com/watch?v=..."

"Check if my History notebook has an audio overview"
```

---

## CLI Commands

```bash
notebooklm-mcp auth   # One-time Google login (opens browser)
notebooklm-mcp run    # Start MCP server
notebooklm-mcp info   # Show authentication status
```

---

## Project Structure

```
notebooklm-mcp/
├── packages/
│   ├── node/                 # Node.js/TypeScript package
│   │   ├── package.json
│   │   └── src/
│   │       ├── index.ts      # MCP server
│   │       ├── client.ts     # Playwright automation
│   │       └── cli.ts        # CLI entry point
│   │
│   └── python/               # Python package
│       ├── pyproject.toml
│       └── src/notebooklm_mcp/
│           ├── server.py     # MCP server
│           ├── client.py     # Playwright automation
│           └── cli.py        # CLI entry point
│
└── README.md
```

---

## Data Storage

Credentials are stored securely in your user data directory:

| Platform | Location |
|----------|----------|
| **macOS** | `~/Library/Application Support/notebooklm-mcp/` |
| **Linux** | `~/.local/share/notebooklm-mcp/` |
| **Windows** | `C:\Users\<user>\AppData\Local\notebooklm-mcp\` |

---

## Security

- ✅ **Safe Mode**: No delete operations implemented
- ✅ **Local Storage**: Credentials stored locally only
- ✅ **Git-Ignored**: Auth files excluded from version control

---

## License

MIT
