#!/usr/bin/env python3
"""
maintenance.py - Project Verification & Safe Cleanup Script

This script verifies the integrity of the notebooklm-mcp project
and performs SAFE cleanup of temporary files.

SAFETY GUARANTEES:
  ✅ NEVER touches user_data/ (cookie storage)
  ✅ NEVER modifies src/ (except __pycache__)
  ✅ Only removes standard temporary debris

Usage:
    uv run python maintenance.py
"""

from pathlib import Path
import sys
import shutil

# =============================================================================
# Configuration
# =============================================================================

PROJECT_ROOT = Path(__file__).parent

# Files that MUST exist for the project to be valid
REQUIRED_FILES = [
    "pyproject.toml",
    "README.md",
    "src/notebooklm_mcp/__init__.py",
    "src/notebooklm_mcp/cli.py",
    "src/notebooklm_mcp/client.py",
    "src/notebooklm_mcp/server.py",
    "src/notebooklm_mcp/config.py",
]

# Directories that are PROTECTED and must NEVER be deleted
PROTECTED_DIRS = {
    "user_data",
    "src",
    ".git",
    ".venv",
    "venv",
}

# Files/directories that are SAFE to delete (temporary debris)
SAFE_TO_DELETE = {
    "__pycache__",
    ".DS_Store",
    ".pytest_cache",
    "dist",
    "build",
    ".ruff_cache",
    ".mypy_cache",
}

# File patterns that are safe to delete
SAFE_PATTERNS = [
    "*.egg-info",
    "*.pyc",
    "*.pyo",
    ".coverage",
]

# =============================================================================
# Verification Functions
# =============================================================================

def check_structure() -> tuple[bool, list[str]]:
    """Verify all required files exist."""
    missing = []
    for file_path in REQUIRED_FILES:
        full_path = PROJECT_ROOT / file_path
        if not full_path.exists():
            missing.append(file_path)
    
    return len(missing) == 0, missing


def check_dependencies() -> tuple[bool, list[str]]:
    """Verify required dependencies can be imported."""
    missing = []
    
    deps_to_check = [
        ("mcp", "mcp"),
        ("playwright", "playwright"),
        ("pydantic", "pydantic"),
        ("typer", "typer"),
        ("fastmcp", "fastmcp"),
        ("platformdirs", "platformdirs"),
    ]
    
    for module_name, display_name in deps_to_check:
        try:
            __import__(module_name)
        except ImportError:
            missing.append(display_name)
    
    return len(missing) == 0, missing


def check_syntax() -> tuple[bool, dict[str, str]]:
    """Compile all Python files to check for syntax errors."""
    errors = {}
    src_dir = PROJECT_ROOT / "src"
    
    if not src_dir.exists():
        return False, {"src/": "Directory does not exist"}
    
    for py_file in src_dir.rglob("*.py"):
        try:
            with open(py_file, "r", encoding="utf-8") as f:
                source = f.read()
            compile(source, str(py_file), "exec")
        except SyntaxError as e:
            rel_path = py_file.relative_to(PROJECT_ROOT)
            errors[str(rel_path)] = f"Line {e.lineno}: {e.msg}"
    
    return len(errors) == 0, errors


def check_auth() -> tuple[bool, str]:
    """Check if authentication data exists."""
    # Check local user_data first
    local_auth = PROJECT_ROOT / "user_data" / "auth.json"
    if local_auth.exists():
        return True, str(local_auth)
    
    # Check platform-specific location
    try:
        from platformdirs import user_data_dir
        platform_auth = Path(user_data_dir("notebooklm-mcp", "notebooklm-mcp")) / "auth.json"
        if platform_auth.exists():
            return True, str(platform_auth)
    except ImportError:
        pass
    
    return False, ""


# =============================================================================
# Cleanup Functions
# =============================================================================

def is_safe_to_delete(path: Path) -> bool:
    """Check if a path is safe to delete (not protected)."""
    # Never delete protected directories
    for protected in PROTECTED_DIRS:
        if protected in path.parts:
            # Exception: __pycache__ inside src is OK to delete
            if path.name == "__pycache__":
                return True
            # Exception: .pyc files inside src are OK to delete
            if path.suffix in (".pyc", ".pyo"):
                return True
            return False
    
    return True


def clean_debris() -> list[str]:
    """
    Remove temporary files/directories safely.
    
    Returns a list of deleted paths for logging.
    """
    deleted = []
    
    # Delete directories
    for item_name in SAFE_TO_DELETE:
        for found in PROJECT_ROOT.rglob(item_name):
            if not is_safe_to_delete(found):
                continue
            
            try:
                if found.is_dir():
                    shutil.rmtree(found)
                    deleted.append(f"[DIR]  {found.relative_to(PROJECT_ROOT)}")
                elif found.is_file():
                    found.unlink()
                    deleted.append(f"[FILE] {found.relative_to(PROJECT_ROOT)}")
            except Exception as e:
                print(f"  ⚠ Could not delete {found}: {e}")
    
    # Delete files matching patterns
    for pattern in SAFE_PATTERNS:
        for found in PROJECT_ROOT.rglob(pattern):
            if not is_safe_to_delete(found):
                continue
            
            try:
                if found.is_dir():
                    shutil.rmtree(found)
                    deleted.append(f"[DIR]  {found.relative_to(PROJECT_ROOT)}")
                elif found.is_file():
                    found.unlink()
                    deleted.append(f"[FILE] {found.relative_to(PROJECT_ROOT)}")
            except Exception as e:
                print(f"  ⚠ Could not delete {found}: {e}")
    
    return deleted


# =============================================================================
# Report Generation
# =============================================================================

def print_header(title: str) -> None:
    print()
    print("=" * 60)
    print(f"  {title}")
    print("=" * 60)


def print_result(name: str, passed: bool, details: str = "") -> None:
    status = "✅ PASS" if passed else "❌ FAIL"
    print(f"  {status}: {name}")
    if details:
        for line in details.split("\n"):
            print(f"         {line}")


def print_warning(message: str) -> None:
    print(f"  ⚠️  WARNING: {message}")


# =============================================================================
# Main
# =============================================================================

def main() -> int:
    print_header("NotebookLM MCP - Maintenance Script")
    print(f"  Project Root: {PROJECT_ROOT}")
    
    all_passed = True
    
    # --- Structure Check ---
    print_header("1. Structure Check")
    passed, missing = check_structure()
    if passed:
        print_result("All required files present", True)
    else:
        print_result("Missing files", False, "\n".join(f"- {f}" for f in missing))
        all_passed = False
    
    # --- Dependency Check ---
    print_header("2. Dependency Check")
    passed, missing = check_dependencies()
    if passed:
        print_result("All dependencies installed", True)
    else:
        print_result("Dependencies missing", False, ", ".join(missing))
        print_warning("Run 'uv sync' to install dependencies")
        all_passed = False
    
    # --- Syntax Check ---
    print_header("3. Syntax Check")
    passed, errors = check_syntax()
    if passed:
        print_result("All Python files compile successfully", True)
    else:
        error_details = "\n".join(f"- {f}: {e}" for f, e in errors.items())
        print_result("Syntax errors found", False, error_details)
        all_passed = False
    
    # --- Auth Check ---
    print_header("4. Authentication Check")
    passed, auth_path = check_auth()
    if passed:
        print_result("Auth data found", True, auth_path)
    else:
        print_warning("Auth data missing. Run 'notebooklm-mcp auth'")
    
    # --- Cleanup ---
    print_header("5. Cleanup (Removing Temporary Files)")
    deleted = clean_debris()
    if deleted:
        print(f"  Deleted {len(deleted)} items:")
        for item in deleted:
            print(f"    {item}")
    else:
        print("  No temporary files to clean.")
    
    # --- Summary ---
    print_header("Summary")
    if all_passed:
        print("  🎉 All checks passed! Project is ready.")
        return 0
    else:
        print("  ⚠️  Some checks failed. Review the output above.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
