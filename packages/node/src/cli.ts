#!/usr/bin/env node
/**
 * NotebookLM MCP - CLI Entry Point
 */

import { program } from 'commander';
import { existsSync } from 'fs';
import { runAuth, getAuthStatePath } from './client.js';
import { startServer } from './index.js';

program
    .name('notebooklm-mcp')
    .description('MCP Server for Google NotebookLM automation')
    .version('0.1.0');

program
    .command('auth')
    .description('Run one-time interactive Google login')
    .action(async () => {
        try {
            await runAuth();
        } catch (error) {
            console.error('Authentication failed:', error);
            process.exit(1);
        }
    });

program
    .command('run')
    .description('Start the MCP server')
    .action(async () => {
        const authPath = getAuthStatePath();
        if (!existsSync(authPath)) {
            console.error("Error: Not authenticated. Run 'notebooklm-mcp auth' first.");
            process.exit(1);
        }
        await startServer();
    });

program
    .command('info')
    .description('Show configuration and authentication status')
    .action(() => {
        const authPath = getAuthStatePath();
        const isAuth = existsSync(authPath);

        console.log('\nNotebookLM MCP - Info');
        console.log('-'.repeat(40));
        console.log(`Auth state file:   ${authPath}`);
        console.log(`Authenticated:     ${isAuth ? '✓ Yes' : '✗ No'}`);
        console.log();
    });

program.parse();
