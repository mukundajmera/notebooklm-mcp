/**
 * NotebookLM MCP Server
 * 
 * Exposes tools for listing notebooks, querying them, adding sources,
 * and checking audio overviews.
 */

import { Server } from '@modelcontextprotocol/sdk/server/index.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import {
    CallToolRequestSchema,
    ListToolsRequestSchema,
} from '@modelcontextprotocol/sdk/types.js';
import { NotebookLMClient } from './client.js';

// =============================================================================
// Tool Definitions
// =============================================================================

const TOOLS = [
    {
        name: 'list_notebooks',
        description: 'List all notebooks in the user\'s NotebookLM account. Returns notebooks with their IDs, titles, and URLs.',
        inputSchema: {
            type: 'object',
            properties: {},
            required: [],
        },
    },
    {
        name: 'ask_notebook',
        description: 'Ask a question to a specific NotebookLM notebook. The notebook\'s AI will analyze its sources and generate a response.',
        inputSchema: {
            type: 'object',
            properties: {
                notebook_id: {
                    type: 'string',
                    description: 'The unique ID of the notebook (from list_notebooks)',
                },
                question: {
                    type: 'string',
                    description: 'Your question or prompt for the notebook AI',
                },
            },
            required: ['notebook_id', 'question'],
        },
    },
    {
        name: 'add_source_to_notebook',
        description: 'Add a URL source to a NotebookLM notebook. This is a non-destructive operation.',
        inputSchema: {
            type: 'object',
            properties: {
                notebook_id: {
                    type: 'string',
                    description: 'The unique ID of the notebook',
                },
                url: {
                    type: 'string',
                    description: 'The URL to add as a source',
                },
            },
            required: ['notebook_id', 'url'],
        },
    },
    {
        name: 'check_audio_overview',
        description: 'Check if a NotebookLM notebook has an Audio Overview. This is a read-only operation.',
        inputSchema: {
            type: 'object',
            properties: {
                notebook_id: {
                    type: 'string',
                    description: 'The unique ID of the notebook',
                },
            },
            required: ['notebook_id'],
        },
    },
];

// =============================================================================
// Server Implementation
// =============================================================================

export async function startServer(): Promise<void> {
    const server = new Server(
        {
            name: 'notebooklm',
            version: '0.1.0',
        },
        {
            capabilities: {
                tools: {},
            },
        }
    );

    // List tools handler
    server.setRequestHandler(ListToolsRequestSchema, async () => ({
        tools: TOOLS,
    }));

    // Call tool handler
    server.setRequestHandler(CallToolRequestSchema, async (request) => {
        const { name, arguments: args } = request.params;

        const client = new NotebookLMClient();

        try {
            await client.init();

            switch (name) {
                case 'list_notebooks': {
                    const notebooks = await client.getNotebooks();
                    return {
                        content: [
                            {
                                type: 'text',
                                text: JSON.stringify(notebooks, null, 2),
                            },
                        ],
                    };
                }

                case 'ask_notebook': {
                    const { notebook_id, question } = args as { notebook_id: string; question: string };
                    const response = await client.queryNotebook(notebook_id, question);
                    return {
                        content: [
                            {
                                type: 'text',
                                text: JSON.stringify({
                                    notebook_id,
                                    query: question,
                                    response: response.text,
                                    sources: response.sources,
                                }, null, 2),
                            },
                        ],
                    };
                }

                case 'add_source_to_notebook': {
                    const { notebook_id, url } = args as { notebook_id: string; url: string };
                    const result = await client.addUrlSource(notebook_id, url);
                    return {
                        content: [
                            {
                                type: 'text',
                                text: JSON.stringify({
                                    notebook_id,
                                    url,
                                    status: result,
                                }, null, 2),
                            },
                        ],
                    };
                }

                case 'check_audio_overview': {
                    const { notebook_id } = args as { notebook_id: string };
                    const result = await client.getAudioOverview(notebook_id);
                    const hasAudio = result.toLowerCase().includes('found') && !result.toLowerCase().includes('no audio');
                    return {
                        content: [
                            {
                                type: 'text',
                                text: JSON.stringify({
                                    notebook_id,
                                    has_audio: hasAudio,
                                    message: result,
                                }, null, 2),
                            },
                        ],
                    };
                }

                default:
                    throw new Error(`Unknown tool: ${name}`);
            }
        } finally {
            await client.close();
        }
    });

    // Connect via stdio
    const transport = new StdioServerTransport();
    await server.connect(transport);

    console.error('NotebookLM MCP server running on stdio');
}
