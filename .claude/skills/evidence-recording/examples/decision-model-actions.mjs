import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import { join, resolve } from 'node:path';

const repoRoot = resolve(fileURLToPath(new URL('../../../..', import.meta.url)));
const e2eDir = process.env.NETGUARD_E2E_UI_DIR ?? join(repoRoot, 'tests/e2e/ui');
const { chromium } = createRequire(join(e2eDir, 'package.json'))('playwright');

const baseUrl = process.env.NETGUARD_URL ?? 'http://127.0.0.1:4000';
const masterKey = process.env.NETGUARD_MASTER_KEY;
if (!masterKey) {
  console.error('NETGUARD_MASTER_KEY is required');
  process.exit(2);
}

const width = Number(process.env.RECORD_WIDTH ?? 1920);
const height = Number(process.env.RECORD_HEIGHT ?? 1080);
const browser = await chromium.launch({
  headless: false,
  args: [`--window-size=${width},${height}`, '--window-position=0,0', '--disable-gpu', '--no-sandbox'],
});
const page = await browser.newPage({ viewport: null });
const pause = () => page.waitForTimeout(800);

try {
  await page.goto(`${baseUrl}/ui/login`);
  await page.getByPlaceholder('Enter your username').fill('admin');
  await page.getByPlaceholder('Enter your password').fill(masterKey);
  await page.getByRole('button', { name: 'Login', exact: true }).click();
  await page.waitForURL((url) => !url.pathname.includes('/login'));

  await page.goto(`${baseUrl}/ui/guardrails`);
  await page.getByRole('button', { name: 'Add New Guardrail' }).click();
  await page.getByText('Add Provider Guardrail').click();
  const dialog = page.getByRole('dialog');
  await dialog.getByRole('combobox').first().click();
  await page.keyboard.type('Decision');
  await page.getByRole('option', { name: 'Decision Model' }).click();
  await dialog.getByLabel(/guardrail name/i).fill('route-probe (not saved)');
  await pause();
  await dialog.getByRole('button', { name: 'Next' }).click();
  await dialog.getByRole('button', { name: /add question/i }).click();
  await pause();

  await dialog.getByLabel('Question 1 action').click();
  const options = await page.getByRole('option').allInnerTexts();
  const actions = options.map((text) => text.trim()).filter(Boolean);
  await page.waitForTimeout(2000);
  console.log(JSON.stringify({ decisionModelActions: actions }));
  process.exitCode = actions.some((text) => /route/i.test(text)) ? 1 : 0;
} finally {
  await browser.close();
}
