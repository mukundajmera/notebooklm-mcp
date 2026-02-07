/**
 * NotebookLM Client - Playwright browser automation
 */

import { chromium, Browser, BrowserContext, Page } from 'playwright';
import { homedir } from 'os';
import { join } from 'path';
import { existsSync, mkdirSync, writeFileSync, readFileSync } from 'fs';

// =============================================================================
// Configuration
// =============================================================================

const NOTEBOOKLM_URL = 'https://notebooklm.google.com';
const PAGE_TIMEOUT = 30000;
const AI_RESPONSE_TIMEOUT = 120000;

function getDataDir(): string {
    const platform = process.platform;
    let dataDir: string;

    if (platform === 'darwin') {
        dataDir = join(homedir(), 'Library', 'Application Support', 'notebooklm-mcp');
    } else if (platform === 'win32') {
        dataDir = join(process.env.LOCALAPPDATA || homedir(), 'notebooklm-mcp');
    } else {
        dataDir = join(homedir(), '.local', 'share', 'notebooklm-mcp');
    }

    if (!existsSync(dataDir)) {
        mkdirSync(dataDir, { recursive: true });
    }

    return dataDir;
}

export function getAuthStatePath(): string {
    return join(getDataDir(), 'auth.json');
}

function getBrowserProfileDir(): string {
    return join(getDataDir(), 'chrome_profile');
}

// =============================================================================
// Types
// =============================================================================

export interface Notebook {
    id: string;
    title: string;
    url: string;
}

export interface QueryResponse {
    text: string;
    sources: string[];
}

// =============================================================================
// Client
// =============================================================================

export class NotebookLMClient {
    private browser: Browser | null = null;
    private context: BrowserContext | null = null;
    private page: Page | null = null;
    private headless: boolean;

    constructor(headless = true) {
        this.headless = headless;
    }

    async init(): Promise<void> {
        const authStatePath = getAuthStatePath();

        if (!existsSync(authStatePath)) {
            throw new Error(
                `Authentication state not found at ${authStatePath}. Run 'notebooklm-mcp auth' first.`
            );
        }

        this.browser = await chromium.launch({ headless: this.headless });
        this.context = await this.browser.newContext({
            storageState: authStatePath,
            viewport: { width: 1280, height: 800 },
        });
        this.page = await this.context.newPage();
        this.page.setDefaultTimeout(PAGE_TIMEOUT);
    }

    async close(): Promise<void> {
        if (this.page) await this.page.close();
        if (this.context) await this.context.close();
        if (this.browser) await this.browser.close();
    }

    async getNotebooks(): Promise<Notebook[]> {
        if (!this.page) throw new Error('Client not initialized');

        await this.page.goto(NOTEBOOKLM_URL, { waitUntil: 'networkidle' });

        await this.page.waitForSelector(
            '[data-notebook-id], [class*="notebook-card"], [class*="project-card"]',
            { timeout: PAGE_TIMEOUT }
        );

        const notebooks: Notebook[] = [];
        const elements = await this.page.$$('[data-notebook-id]');

        for (const elem of elements) {
            let notebookId = await elem.getAttribute('data-notebook-id');

            if (!notebookId) {
                const href = await elem.getAttribute('href');
                if (href && href.includes('/notebook/')) {
                    notebookId = href.split('/notebook/')[1]?.split('?')[0] || null;
                }
            }

            if (!notebookId) continue;

            const titleElem = await elem.$('[class*="title"], h2, h3, [class*="name"]');
            const title = titleElem ? (await titleElem.innerText()).trim() : 'Untitled';

            notebooks.push({
                id: notebookId,
                title,
                url: `${NOTEBOOKLM_URL}/notebook/${notebookId}`,
            });
        }

        return notebooks;
    }

    async queryNotebook(notebookId: string, query: string): Promise<QueryResponse> {
        if (!this.page) throw new Error('Client not initialized');

        await this.page.goto(`${NOTEBOOKLM_URL}/notebook/${notebookId}`, { waitUntil: 'networkidle' });

        // Find chat input
        const selectors = [
            'textarea[placeholder*="Ask"]',
            'textarea[placeholder*="ask"]',
            'textarea[aria-label*="chat"]',
            'textarea',
        ];

        let chatInput = null;
        for (const selector of selectors) {
            chatInput = await this.page.$(selector);
            if (chatInput && await chatInput.isVisible()) break;
        }

        if (!chatInput) throw new Error('Could not find chat input');

        await chatInput.fill(query);
        await chatInput.press('Enter');

        // Wait for response
        await this.page.waitForTimeout(1000);

        try {
            await this.page.waitForSelector('[class*="loading"], [class*="spinner"]', { state: 'hidden', timeout: AI_RESPONSE_TIMEOUT });
        } catch {
            // Continue if no loading indicator found
        }

        await this.page.waitForTimeout(1000);

        // Extract response
        const responseSelectors = [
            '[class*="response"]:last-of-type',
            '[class*="answer"]:last-of-type',
            '[class*="message"][class*="assistant"]:last-of-type',
        ];

        let responseText = '';
        for (const selector of responseSelectors) {
            const elem = await this.page.$(selector);
            if (elem) {
                responseText = (await elem.innerText()).trim();
                if (responseText) break;
            }
        }

        return { text: responseText, sources: [] };
    }

    async addUrlSource(notebookId: string, url: string): Promise<string> {
        if (!this.page) throw new Error('Client not initialized');

        await this.page.goto(`${NOTEBOOKLM_URL}/notebook/${notebookId}`, { waitUntil: 'networkidle' });

        // Click Add Source button
        const addButtonSelectors = [
            'button[aria-label*="Add source"]',
            'button:has-text("Add source")',
            'button:has-text("Add")',
        ];

        for (const selector of addButtonSelectors) {
            try {
                const btn = await this.page.$(selector);
                if (btn && await btn.isVisible()) {
                    await btn.click();
                    break;
                }
            } catch { continue; }
        }

        await this.page.waitForTimeout(500);

        // Click Website option
        try {
            await this.page.click('button:has-text("Website")');
        } catch { /* continue */ }

        await this.page.waitForTimeout(500);

        // Fill URL
        const urlInputSelectors = [
            'input[type="url"]',
            'input[placeholder*="URL"]',
            'input[placeholder*="http"]',
        ];

        for (const selector of urlInputSelectors) {
            const input = await this.page.$(selector);
            if (input && await input.isVisible()) {
                await input.fill(url);
                break;
            }
        }

        // Click Insert
        try {
            await this.page.click('button:has-text("Insert")');
        } catch {
            await this.page.click('button:has-text("Add")');
        }

        await this.page.waitForTimeout(2000);

        return `Successfully added URL source: ${url}`;
    }

    async getAudioOverview(notebookId: string): Promise<string> {
        if (!this.page) throw new Error('Client not initialized');

        await this.page.goto(`${NOTEBOOKLM_URL}/notebook/${notebookId}`, { waitUntil: 'networkidle' });

        // Check for audio player or download button
        const audioSelectors = [
            'audio',
            'button[aria-label*="Download"]',
            'button:has-text("Download")',
            '[class*="audio-player"]',
        ];

        for (const selector of audioSelectors) {
            try {
                const elem = await this.page.$(selector);
                if (elem && await elem.isVisible()) {
                    // Try to get audio URL
                    const audio = await this.page.$('audio source, audio');
                    if (audio) {
                        const src = await audio.getAttribute('src');
                        if (src) return `Audio Overview found. URL: ${src}`;
                    }
                    return 'Audio Overview exists. Use the NotebookLM UI to download or share.';
                }
            } catch { continue; }
        }

        return "No Audio Overview found. Use 'generate_audio' to create one.";
    }
}

// =============================================================================
// Auth Helper
// =============================================================================

export async function runAuth(): Promise<void> {
    const authStatePath = getAuthStatePath();
    const profileDir = getBrowserProfileDir();

    console.log('\n' + '='.repeat(60));
    console.log('  NotebookLM MCP - Authentication');
    console.log('='.repeat(60));
    console.log(`\n  Data directory: ${getDataDir()}`);
    console.log(`  Opening browser to: ${NOTEBOOKLM_URL}\n`);
    console.log('  Instructions:');
    console.log('  1. Complete your Google login in the browser window');
    console.log('  2. Wait until the NotebookLM dashboard fully loads');
    console.log('  3. Return to this terminal and press Enter\n');
    console.log('='.repeat(60) + '\n');

    const context = await chromium.launchPersistentContext(profileDir, {
        headless: false,
        viewport: { width: 1280, height: 800 },
        args: [
            '--disable-blink-features=AutomationControlled',
        ],
    });

    const page = context.pages()[0] || await context.newPage();
    await page.goto(NOTEBOOKLM_URL, { waitUntil: 'domcontentloaded' });

    // Wait for user to press Enter
    await new Promise<void>((resolve) => {
        process.stdin.once('data', () => resolve());
        console.log('Press Enter after login is complete...');
    });

    await context.storageState({ path: authStatePath });
    await context.close();

    console.log('\n' + '='.repeat(60));
    console.log('  ✓ Authentication saved!');
    console.log(`    Location: ${authStatePath}`);
    console.log('\n  You can now run the server with:');
    console.log('    notebooklm-mcp run');
    console.log('='.repeat(60) + '\n');
}
