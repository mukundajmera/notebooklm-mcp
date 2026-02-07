"""
NotebookLM MCP - MCP Server for Google NotebookLM automation.

Install from GitHub:
    uv tool install git+https://github.com/YOUR_USERNAME/notebooklm-mcp.git

Usage:
    notebooklm-mcp auth  # One-time login
    notebooklm-mcp run   # Start MCP server
"""

__version__ = "0.1.0"

from .client import NotebookLMClient, Notebook, QueryResponse
from .config import get_data_dir, get_auth_state_path

__all__ = [
    "NotebookLMClient",
    "Notebook",
    "QueryResponse",
    "get_data_dir",
    "get_auth_state_path",
    "__version__",
]
