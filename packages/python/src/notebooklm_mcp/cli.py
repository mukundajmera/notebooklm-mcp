"""
NotebookLM MCP - Unified CLI.

Provides two commands:
- notebooklm-mcp auth: Run interactive Google login
- notebooklm-mcp run: Start the MCP server
"""

import sys

import typer

from .config import (
    NOTEBOOKLM_URL,
    get_auth_state_path,
    get_browser_profile_dir,
    get_data_dir,
)

app = typer.Typer(
    name="notebooklm-mcp",
    help="MCP Server for Google NotebookLM automation.",
    add_completion=False,
)


@app.command()
def auth() -> None:
    """
    Run one-time interactive Google login.
    
    Opens a browser window for you to log in to your Google account.
    Session is saved for future use by the MCP server.
    """
    from playwright.sync_api import sync_playwright

    auth_state_path = get_auth_state_path()
    browser_profile_dir = get_browser_profile_dir()

    typer.echo()
    typer.echo("=" * 60)
    typer.secho("  NotebookLM MCP - Authentication", fg=typer.colors.CYAN, bold=True)
    typer.echo("=" * 60)
    typer.echo()
    typer.echo(f"  Data directory: {get_data_dir()}")
    typer.echo(f"  Opening browser to: {NOTEBOOKLM_URL}")
    typer.echo()
    typer.echo("  Instructions:")
    typer.echo("  1. Complete your Google login in the browser window")
    typer.echo("  2. Wait until the NotebookLM dashboard fully loads")
    typer.echo("  3. Return to this terminal and press Enter")
    typer.echo()
    typer.echo("=" * 60)
    typer.echo()

    with sync_playwright() as p:
        # Use persistent context to avoid Google's bot detection
        context = p.chromium.launch_persistent_context(
            user_data_dir=str(browser_profile_dir),
            headless=False,
            viewport={"width": 1280, "height": 800},
            channel="chromium",
            args=[
                "--disable-blink-features=AutomationControlled",
                "--disable-features=IsolateOrigins,site-per-process",
            ],
            ignore_default_args=["--enable-automation"],
        )

        page = context.pages[0] if context.pages else context.new_page()

        try:
            page.goto(NOTEBOOKLM_URL, wait_until="domcontentloaded")
            input("Press Enter after login is complete...")

            # Save authenticated state
            context.storage_state(path=str(auth_state_path))

            typer.echo()
            typer.echo("=" * 60)
            typer.secho(f"  ✓ Authentication saved!", fg=typer.colors.GREEN, bold=True)
            typer.echo(f"    Location: {auth_state_path}")
            typer.echo()
            typer.echo("  You can now run the server with:")
            typer.secho("    notebooklm-mcp run", fg=typer.colors.CYAN)
            typer.echo("=" * 60)
            typer.echo()

        except KeyboardInterrupt:
            typer.secho("\n  ✗ Authentication cancelled.", fg=typer.colors.RED)
            sys.exit(1)
        except Exception as e:
            typer.secho(f"\n  ✗ Error: {e}", fg=typer.colors.RED)
            sys.exit(1)
        finally:
            context.close()


@app.command()
def run() -> None:
    """
    Start the MCP server.
    
    Runs the FastMCP server that exposes NotebookLM tools.
    Requires prior authentication via 'notebooklm-mcp auth'.
    """
    from .server import main as server_main

    # Check if authenticated
    auth_state_path = get_auth_state_path()
    if not auth_state_path.exists():
        typer.secho(
            "Error: Not authenticated. Run 'notebooklm-mcp auth' first.",
            fg=typer.colors.RED,
        )
        sys.exit(1)

    server_main()


@app.command()
def info() -> None:
    """Show configuration and authentication status."""
    auth_state_path = get_auth_state_path()
    data_dir = get_data_dir()

    typer.echo()
    typer.secho("NotebookLM MCP - Info", fg=typer.colors.CYAN, bold=True)
    typer.echo("-" * 40)
    typer.echo(f"Data directory:    {data_dir}")
    typer.echo(f"Auth state file:   {auth_state_path}")
    typer.echo(f"Authenticated:     {'✓ Yes' if auth_state_path.exists() else '✗ No'}")
    typer.echo()


if __name__ == "__main__":
    app()
