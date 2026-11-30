import { test, expect } from '@playwright/test';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createInterface } from 'node:readline';

for (const where of ['Local', 'AWS'] as const) {
  test(`${where} chat updates one trace and retains the execution's outcome`, async ({ page }) => {
    const dir = await mkdtemp(join(tmpdir(), 'load-chat-test-'));
    const local = where === 'Local';
    const arn = `arn:aws:states:us-east-1:${local ? '123456789012:execution:edgartools-load' : '690839588395:execution:edgartools-prod-load-run'}:chat-test`;
    const advance = join(dir, 'advance');
    const finish = join(dir, 'finish');
    await writeFile(join(dir, 'aws'), `#!/usr/bin/env node
const { existsSync } = require('node:fs');
const args = process.argv;
const arn = args[args.indexOf('--execution-arn') + 1];
if (arn !== ${JSON.stringify(arn)} || args.includes('--endpoint-url') !== ${local}) process.exit(2);
const status = existsSync(${JSON.stringify(finish)}) ? '${local ? 'SUCCEEDED' : 'FAILED'}' : 'RUNNING';
console.log(JSON.stringify({ executionArn: arn, status, input: JSON.stringify(${local ? "{run:'chat-test', plan:false}" : '{}'}) }));
`, { mode: 0o700 });
    await writeFile(join(dir, 'uv'), `#!/usr/bin/env node
const { existsSync } = require('node:fs');
if (process.argv.at(-1) !== 'chat-test') process.exit(2);
console.log('LOAD_PROGRESS wrong-run: unrelated run');
console.log('LOAD_PROGRESS chat-test: 0/2 steps complete; sec/company bundles 1/4.');
const timer = setInterval(() => {
  if (!existsSync(${JSON.stringify(advance)})) return;
  clearInterval(timer);
  console.log('LOAD_PROGRESS chat-test: sec/company bundles 2/4.');
  console.log('LOAD_PROGRESS chat-test: status unavailable — the exporter has no healthy reading.');
  if (${local}) console.log('LOAD_PROGRESS chat-test: COMPLETE — 2/2 steps complete.');
  setInterval(() => {}, 1000);
}, 25);
`, { mode: 0o700 });
    const server = spawn('bun', ['server.ts'], { env: { ...process.env, PORT: '0', PATH: `${dir}:${process.env.PATH}` } });
    const lines = createInterface({ input: server.stdout });
    const exiting = once(server, 'exit');
    try {
      const url = await Promise.race([
        once(lines, 'line').then(([line]) => String(line).replace('Load chat: ', '')),
        exiting.then(() => { throw new Error('Load chat server exited early'); }),
      ]);
      await page.goto(url);
      await page.getByLabel('Execution ARN').fill(arn);
      await page.getByRole('button', { name: 'Follow load' }).click();
      const trace = page.getByRole('article', { name: `${where} load chat-test` });
      await expect(trace.getByRole('status')).toContainText('bundles 1/4');
      await trace.getByText('Recent load milestones').click();
      await writeFile(advance, '');
      await expect(trace.getByText('sec/company bundles 2/4.', { exact: true })).toBeVisible();
      await expect(trace.getByRole('status')).toContainText(local ? 'Waiting for Step Functions' : 'Monitoring unavailable');
      await expect(page.getByText('unrelated run')).toHaveCount(0);
      await writeFile(finish, '');
      await expect(trace.getByRole('status')).toContainText(local ? 'confirmed the load completed' : 'reported a failure', { timeout: 19_000 });
      await expect(trace).toHaveCount(1);
      await expect(trace.getByText('sec/company bundles 2/4.', { exact: true })).toBeVisible();
      await expect(page.getByRole('button', { name: 'Follow load' })).toBeEnabled();
    } finally {
      await page.close();
      server.kill();
      await exiting;
      await rm(dir, { recursive: true, force: true });
    }
  });
}
