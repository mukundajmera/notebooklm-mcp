"""
NotebookLM MCP - Configuration and path management.

Uses platformdirs for cross-platform, portable credential storage.
Credentials are stored in the user's standard application data directory,
NOT in the package installation directory.
"""

from pathlib import Path

from platformdirs import user_data_dir

# =============================================================================
# Application Identifiers
# =============================================================================

APP_NAME = "notebooklm-mcp"
APP_AUTHOR = "notebooklm-mcp"

# =============================================================================
# Paths
# =============================================================================


def get_data_dir() -> Path:
    """
    Get the platform-appropriate data directory for storing credentials.
    
    Returns:
        - macOS: ~/Library/Application Support/notebooklm-mcp
        - Linux: ~/.local/share/notebooklm-mcp
        - Windows: C:/Users/<user>/AppData/Local/notebooklm-mcp
    """
    data_dir = Path(user_data_dir(APP_NAME, APP_AUTHOR))
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


def get_auth_state_path() -> Path:
    """Get the path to the authentication state file."""
    return get_data_dir() / "auth.json"


def get_browser_profile_dir() -> Path:
    """Get the path to the browser profile directory."""
    profile_dir = get_data_dir() / "chrome_profile"
    profile_dir.mkdir(parents=True, exist_ok=True)
    return profile_dir


# =============================================================================
# Constants
# =============================================================================

NOTEBOOKLM_URL = "https://notebooklm.google.com"

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/122.0.0.0 Safari/537.36"
)

# Timeout settings (milliseconds)
PAGE_TIMEOUT = 30000
AI_RESPONSE_TIMEOUT = 120000  # AI can take time to "think"
