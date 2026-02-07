"""
Async NotebookLM client using Playwright.

This module provides an async context manager for interacting with Google
NotebookLM, including notebook discovery and AI query execution.

Usage:
    async with NotebookLMClient() as client:
        notebooks = await client.get_notebooks()
        response = await client.query_notebook(notebook_id, "What is...?")
"""

import asyncio

from playwright.async_api import async_playwright, Browser, BrowserContext, Page
from pydantic import BaseModel

from .config import (
    NOTEBOOKLM_URL,
    USER_AGENT,
    PAGE_TIMEOUT,
    AI_RESPONSE_TIMEOUT,
    get_auth_state_path,
)


# =============================================================================
# Data Models
# =============================================================================

class Notebook(BaseModel):
    """Represents a NotebookLM notebook."""
    id: str
    title: str
    url: str


class QueryResponse(BaseModel):
    """Response from querying a notebook."""
    text: str
    sources: list[str] = []


# =============================================================================
# Client Implementation
# =============================================================================

class NotebookLMClient:
    """
    Async context manager for NotebookLM automation.
    
    Loads saved authentication state and provides methods for
    listing notebooks and executing AI queries.
    """

    def __init__(self, headless: bool = True) -> None:
        """
        Initialize the client.
        
        Args:
            headless: Run browser in headless mode. Default True for server use.
        """
        self.headless = headless
        self._playwright = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None
        self._page: Page | None = None

    async def __aenter__(self) -> "NotebookLMClient":
        """Enter async context: launch browser and load auth state."""
        auth_state_path = get_auth_state_path()
        
        if not auth_state_path.exists():
            raise FileNotFoundError(
                f"Authentication state not found at {auth_state_path}. "
                "Run 'notebooklm-mcp auth' first."
            )

        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(headless=self.headless)
        self._context = await self._browser.new_context(
            storage_state=str(auth_state_path),
            user_agent=USER_AGENT,
            viewport={"width": 1280, "height": 800},
        )
        self._page = await self._context.new_page()
        self._page.set_default_timeout(PAGE_TIMEOUT)

        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Exit async context: clean up browser resources."""
        if self._page:
            await self._page.close()
        if self._context:
            await self._context.close()
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()

    async def get_notebooks(self) -> list[Notebook]:
        """
        Retrieve all notebooks from the NotebookLM dashboard.
        
        Returns:
            List of Notebook objects with id, title, and url.
        """
        if not self._page:
            raise RuntimeError("Client not initialized. Use 'async with' context.")

        await self._page.goto(NOTEBOOKLM_URL, wait_until="networkidle")

        # Wait for notebook list to appear
        await self._page.wait_for_selector(
            '[data-notebook-id], [class*="notebook-card"], [class*="project-card"]',
            timeout=PAGE_TIMEOUT,
        )

        notebooks: list[Notebook] = []

        # Try multiple selector strategies for robustness
        elements = await self._page.query_selector_all('[data-notebook-id]')
        
        if not elements:
            elements = await self._page.get_by_role("link").filter(
                has=self._page.locator('[class*="notebook"], [class*="project"]')
            ).all()

        if not elements:
            elements = await self._page.query_selector_all(
                '[class*="notebook-card"], [class*="project-card"]'
            )

        for elem in elements:
            notebook_id = await elem.get_attribute("data-notebook-id")
            if not notebook_id:
                href = await elem.get_attribute("href")
                if href and "/notebook/" in href:
                    notebook_id = href.split("/notebook/")[-1].split("?")[0]

            if not notebook_id:
                continue

            title_elem = await elem.query_selector(
                '[class*="title"], h2, h3, [class*="name"]'
            )
            title = "Untitled"
            if title_elem:
                title = (await title_elem.inner_text()).strip()

            notebooks.append(Notebook(
                id=notebook_id,
                title=title,
                url=f"{NOTEBOOKLM_URL}/notebook/{notebook_id}",
            ))

        return notebooks

    async def query_notebook(self, notebook_id: str, query: str) -> QueryResponse:
        """
        Send a query to a specific notebook and wait for AI response.
        
        Args:
            notebook_id: The unique ID of the notebook.
            query: The question or prompt to send.
            
        Returns:
            QueryResponse with the AI-generated text and source citations.
        """
        if not self._page:
            raise RuntimeError("Client not initialized. Use 'async with' context.")

        notebook_url = f"{NOTEBOOKLM_URL}/notebook/{notebook_id}"
        await self._page.goto(notebook_url, wait_until="networkidle")

        chat_input = await self._find_chat_input()
        await chat_input.fill(query)
        await chat_input.press("Enter")

        await self._wait_for_response()

        response_text = await self._extract_response()
        sources = await self._extract_sources()

        return QueryResponse(text=response_text, sources=sources)

    async def _find_chat_input(self):
        """Find the chat input element using multiple strategies."""
        try:
            text_input = self._page.get_by_role("textbox", name="chat")
            if await text_input.count() > 0:
                return text_input.first
        except Exception:
            pass

        selectors = [
            'textarea[placeholder*="Ask"]',
            'textarea[placeholder*="ask"]',
            'textarea[aria-label*="chat"]',
            'input[aria-label*="query"]',
            '[contenteditable="true"]',
            'textarea',
        ]

        for selector in selectors:
            elem = await self._page.query_selector(selector)
            if elem and await elem.is_visible():
                return elem

        raise RuntimeError("Could not find chat input element")

    async def _wait_for_response(self) -> None:
        """Wait for the AI to finish generating its response."""
        thinking_selectors = [
            '[class*="thinking"]',
            '[class*="loading"]',
            '[class*="generating"]',
            '[class*="spinner"]',
        ]

        await asyncio.sleep(0.5)

        for selector in thinking_selectors:
            try:
                await self._page.wait_for_selector(
                    selector,
                    state="hidden",
                    timeout=AI_RESPONSE_TIMEOUT,
                )
                break
            except Exception:
                continue

        await asyncio.sleep(1.0)

    async def _extract_response(self) -> str:
        """Extract the AI response text from the page."""
        response_selectors = [
            '[class*="response"]:last-of-type',
            '[class*="answer"]:last-of-type',
            '[class*="message"][class*="assistant"]:last-of-type',
            '[class*="ai-message"]:last-of-type',
            '[data-message-role="assistant"]:last-of-type',
        ]

        for selector in response_selectors:
            elem = await self._page.query_selector(selector)
            if elem:
                text = await elem.inner_text()
                if text.strip():
                    return text.strip()

        messages = await self._page.query_selector_all('[class*="message"]')
        if messages:
            last_message = messages[-1]
            return (await last_message.inner_text()).strip()

        return ""

    async def _extract_sources(self) -> list[str]:
        """Extract source citations from the response."""
        sources: list[str] = []

        source_selectors = [
            '[class*="citation"]',
            '[class*="source"]',
            '[class*="reference"]',
        ]

        for selector in source_selectors:
            elements = await self._page.query_selector_all(selector)
            for elem in elements:
                text = await elem.inner_text()
                if text.strip():
                    sources.append(text.strip())

        return sources

    # =========================================================================
    # Source Management (Non-Destructive)
    # =========================================================================

    async def add_url_source(self, notebook_id: str, url: str) -> str:
        """
        Add a URL source to a notebook.
        
        Args:
            notebook_id: The unique ID of the notebook.
            url: The URL to add as a source.
            
        Returns:
            Success message string.
        """
        if not self._page:
            raise RuntimeError("Client not initialized. Use 'async with' context.")

        # Navigate to the notebook
        notebook_url = f"{NOTEBOOKLM_URL}/notebook/{notebook_id}"
        await self._page.goto(notebook_url, wait_until="networkidle")

        # Find and click the "Add Source" button (usually a plus icon)
        add_source_selectors = [
            'button[aria-label*="Add source"]',
            'button[aria-label*="Add Source"]',
            '[class*="add-source"]',
            'button:has-text("Add source")',
            'button:has-text("Add")',
            '[data-testid="add-source-button"]',
        ]

        add_button = None
        for selector in add_source_selectors:
            try:
                elem = await self._page.query_selector(selector)
                if elem and await elem.is_visible():
                    add_button = elem
                    break
            except Exception:
                continue

        if not add_button:
            # Try role-based selector
            try:
                add_button = self._page.get_by_role("button", name="Add source")
                if await add_button.count() == 0:
                    add_button = self._page.get_by_role("button", name="Add")
            except Exception:
                pass

        if not add_button:
            raise RuntimeError("Could not find 'Add Source' button")

        await add_button.click()
        await asyncio.sleep(0.5)

        # Look for Website/Link option in the dropdown/modal
        link_option_selectors = [
            'button:has-text("Website")',
            'button:has-text("Link")',
            'button:has-text("URL")',
            '[class*="website"]',
            '[class*="link-option"]',
            '[data-testid="website-source"]',
        ]

        link_option = None
        for selector in link_option_selectors:
            try:
                elem = await self._page.query_selector(selector)
                if elem and await elem.is_visible():
                    link_option = elem
                    break
            except Exception:
                continue

        if not link_option:
            try:
                link_option = self._page.get_by_role("button", name="Website")
                if await link_option.count() == 0:
                    link_option = self._page.get_by_text("Website")
            except Exception:
                pass

        if link_option:
            await link_option.click()
            await asyncio.sleep(0.5)

        # Find the URL input field and paste the URL
        url_input_selectors = [
            'input[type="url"]',
            'input[placeholder*="URL"]',
            'input[placeholder*="url"]',
            'input[placeholder*="http"]',
            'input[aria-label*="URL"]',
            'input[name*="url"]',
            'textarea[placeholder*="URL"]',
        ]

        url_input = None
        for selector in url_input_selectors:
            try:
                elem = await self._page.query_selector(selector)
                if elem and await elem.is_visible():
                    url_input = elem
                    break
            except Exception:
                continue

        if not url_input:
            # Try role-based
            try:
                url_input = self._page.get_by_role("textbox", name="URL")
                if await url_input.count() == 0:
                    url_input = self._page.get_by_placeholder("Paste URL")
            except Exception:
                pass

        if not url_input:
            raise RuntimeError("Could not find URL input field")

        await url_input.fill(url)
        await asyncio.sleep(0.3)

        # Click Insert/Add/Submit button
        insert_button_selectors = [
            'button:has-text("Insert")',
            'button:has-text("Add")',
            'button:has-text("Submit")',
            'button[type="submit"]',
            '[data-testid="insert-source"]',
        ]

        insert_button = None
        for selector in insert_button_selectors:
            try:
                elem = await self._page.query_selector(selector)
                if elem and await elem.is_visible():
                    insert_button = elem
                    break
            except Exception:
                continue

        if insert_button:
            await insert_button.click()

        # Wait for source to be added
        await asyncio.sleep(2.0)
        
        # Wait for loading to complete
        try:
            await self._page.wait_for_selector(
                '[class*="loading"], [class*="spinner"]',
                state="hidden",
                timeout=30000,
            )
        except Exception:
            pass

        return f"Successfully added URL source: {url}"

    # =========================================================================
    # Audio Overview (Read-Only)
    # =========================================================================

    async def get_audio_overview(self, notebook_id: str) -> str:
        """
        Check for and retrieve Audio Overview information from a notebook.
        
        Args:
            notebook_id: The unique ID of the notebook.
            
        Returns:
            Audio URL/info if exists, or message indicating no audio.
        """
        if not self._page:
            raise RuntimeError("Client not initialized. Use 'async with' context.")

        # Navigate to the notebook
        notebook_url = f"{NOTEBOOKLM_URL}/notebook/{notebook_id}"
        await self._page.goto(notebook_url, wait_until="networkidle")

        # Look for Audio Overview section
        audio_section_selectors = [
            '[class*="audio-overview"]',
            '[class*="audio-section"]',
            '[class*="podcast"]',
            '[data-testid="audio-overview"]',
            'section:has-text("Audio Overview")',
            'div:has-text("Audio Overview")',
        ]

        audio_section = None
        for selector in audio_section_selectors:
            try:
                elem = await self._page.query_selector(selector)
                if elem:
                    audio_section = elem
                    break
            except Exception:
                continue

        # Look for Download or Share button (indicates audio exists)
        audio_action_selectors = [
            'button[aria-label*="Download"]',
            'button[aria-label*="download"]',
            'button:has-text("Download")',
            'button[aria-label*="Share"]',
            'button:has-text("Share")',
            'a[download]',
            '[class*="audio-download"]',
            '[class*="audio-share"]',
            'audio',
            '[class*="audio-player"]',
        ]

        for selector in audio_action_selectors:
            try:
                elem = await self._page.query_selector(selector)
                if elem and await elem.is_visible():
                    # Audio exists! Try to get URL
                    
                    # Check for audio element src
                    audio_elem = await self._page.query_selector('audio source, audio')
                    if audio_elem:
                        src = await audio_elem.get_attribute('src')
                        if src:
                            return f"Audio Overview found. URL: {src}"
                    
                    # Check for download link
                    download_link = await self._page.query_selector('a[download], a[href*="audio"]')
                    if download_link:
                        href = await download_link.get_attribute('href')
                        if href:
                            return f"Audio Overview found. Download URL: {href}"
                    
                    # Audio exists but we can't get direct URL
                    return "Audio Overview exists. Use the NotebookLM UI to download or share."
            except Exception:
                continue

        # Check if there's a "Generate" button (audio doesn't exist yet)
        generate_selectors = [
            'button:has-text("Generate")',
            'button:has-text("Create audio")',
            'button:has-text("Create Audio")',
            '[class*="generate-audio"]',
        ]

        for selector in generate_selectors:
            try:
                elem = await self._page.query_selector(selector)
                if elem and await elem.is_visible():
                    return "No Audio Overview found. Use 'generate_audio' to create one."
            except Exception:
                continue

        return "No Audio Overview found. Use 'generate_audio' to create one."

