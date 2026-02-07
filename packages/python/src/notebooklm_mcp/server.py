"""
FastMCP server for NotebookLM.

Exposes tools for listing notebooks and querying them via AI.

Usage:
    notebooklm-mcp run
"""

from fastmcp import FastMCP
from pydantic import BaseModel, Field

from .client import NotebookLMClient


# =============================================================================
# Server Configuration
# =============================================================================

mcp = FastMCP(
    name="notebooklm",
    instructions="MCP server for Google NotebookLM - list notebooks and ask questions",
)


# =============================================================================
# Response Models
# =============================================================================

class NotebookInfo(BaseModel):
    """Information about a notebook."""
    id: str = Field(description="Unique notebook identifier")
    title: str = Field(description="Notebook title")
    url: str = Field(description="Direct URL to the notebook")


class AskResponse(BaseModel):
    """Response from asking a notebook."""
    notebook_id: str = Field(description="ID of the queried notebook")
    query: str = Field(description="The original query")
    response: str = Field(description="AI-generated response")
    sources: list[str] = Field(default_factory=list, description="Source citations")


# =============================================================================
# Tools
# =============================================================================

@mcp.tool()
async def list_notebooks() -> list[NotebookInfo]:
    """
    List all notebooks in the user's NotebookLM account.
    
    Returns a list of notebooks with their IDs, titles, and URLs.
    Use the notebook ID from this list to query specific notebooks.
    
    Requires prior authentication via 'notebooklm-mcp auth'.
    """
    async with NotebookLMClient() as client:
        notebooks = await client.get_notebooks()
        return [
            NotebookInfo(id=nb.id, title=nb.title, url=nb.url)
            for nb in notebooks
        ]


@mcp.tool()
async def ask_notebook(notebook_id: str, question: str) -> AskResponse:
    """
    Ask a question to a specific NotebookLM notebook.
    
    The notebook's AI will analyze its sources and generate a response
    based on the uploaded documents and content.
    
    Args:
        notebook_id: The unique ID of the notebook (from list_notebooks)
        question: Your question or prompt for the notebook AI
    
    Returns:
        AI-generated response with source citations.
    """
    async with NotebookLMClient() as client:
        result = await client.query_notebook(notebook_id, question)
        return AskResponse(
            notebook_id=notebook_id,
            query=question,
            response=result.text,
            sources=result.sources,
        )


# =============================================================================
# Source Management Tools (Non-Destructive)
# =============================================================================

class AddSourceResponse(BaseModel):
    """Response from adding a source."""
    notebook_id: str = Field(description="ID of the notebook")
    url: str = Field(description="URL that was added")
    status: str = Field(description="Status message")


@mcp.tool()
async def add_source_to_notebook(notebook_id: str, url: str) -> AddSourceResponse:
    """
    Add a URL source to a NotebookLM notebook.
    
    This adds a website/webpage as a source that the notebook's AI can
    reference when answering questions.
    
    Args:
        notebook_id: The unique ID of the notebook (from list_notebooks)
        url: The URL to add as a source (must be a valid webpage)
    
    Returns:
        Status message confirming the source was added.
    
    Note:
        This is a non-destructive operation that only adds sources.
    """
    async with NotebookLMClient() as client:
        result = await client.add_url_source(notebook_id, url)
        return AddSourceResponse(
            notebook_id=notebook_id,
            url=url,
            status=result,
        )


# =============================================================================
# Audio Overview Tools (Read-Only)
# =============================================================================

class AudioOverviewResponse(BaseModel):
    """Response from checking audio overview."""
    notebook_id: str = Field(description="ID of the notebook")
    has_audio: bool = Field(description="Whether an audio overview exists")
    message: str = Field(description="Status message or audio URL")


@mcp.tool()
async def check_audio_overview(notebook_id: str) -> AudioOverviewResponse:
    """
    Check if a NotebookLM notebook has an Audio Overview.
    
    Audio Overviews are AI-generated podcast-style audio summaries
    of the notebook's content.
    
    Args:
        notebook_id: The unique ID of the notebook (from list_notebooks)
    
    Returns:
        Information about the audio overview status.
        - If audio exists: contains the audio URL or download info
        - If no audio: instructions to generate one
    
    Note:
        This is a read-only operation. It does not generate or delete audio.
    """
    async with NotebookLMClient() as client:
        result = await client.get_audio_overview(notebook_id)
        has_audio = "found" in result.lower() and "no audio" not in result.lower()
        return AudioOverviewResponse(
            notebook_id=notebook_id,
            has_audio=has_audio,
            message=result,
        )


# =============================================================================
# Entry Point
# =============================================================================

def main() -> None:
    """Run the MCP server."""
    mcp.run()


if __name__ == "__main__":
    main()

