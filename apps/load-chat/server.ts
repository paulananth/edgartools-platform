import { createUIMessageStream, createUIMessageStreamResponse } from 'ai';
import { execFile } from 'node:child_process';
import { setTimeout as delay } from 'node:timers/promises';
import { promisify } from 'node:util';
import { resolve } from 'node:path';
import page from './index.html';
import { executionPattern, type LoadMessage, type Progress } from './progress';

const root = resolve(import.meta.dir, '../..');
const exec = promisify(execFile);
const localArgs = ['--endpoint-url', 'http://localhost:8083'];
const terminal: Partial<Record<string, [Progress['state'], string]>> = {
  SUCCEEDED: ['Complete', 'Step Functions confirmed the load completed. A mirror refresh that failed leaves it complete: the worker\'s log says.'],
  FAILED: ['Failed', 'Step Functions reported a failure. Check the execution history for the failing stage.'],
  ABORTED: ['Cancelled', 'Step Functions confirmed the execution was aborted. This does not confirm all workers stopped.'],
  TIMED_OUT: ['Timed out', 'The Step Functions execution timed out. Check the execution history before resuming.'],
  PENDING_REDRIVE: ['Failed', 'The execution is awaiting redrive. Check the execution history before resuming.'],
};

async function describe(arn: string, local: boolean, signal: AbortSignal) {
  const { stdout } = await exec('aws', [
    'stepfunctions', 'describe-execution', '--execution-arn', arn, '--region', 'us-east-1',
    '--output', 'json', '--no-cli-pager', ...(local ? localArgs : []),
  ], {
    signal, timeout: 12_000,
    env: { ...process.env, AWS_IGNORE_CONFIGURED_ENDPOINT_URLS: 'true',
      ...(local ? { AWS_ACCESS_KEY_ID: 'local', AWS_SECRET_ACCESS_KEY: 'local', AWS_SESSION_TOKEN: '' } : {}) },
  });
  const execution = JSON.parse(stdout);
  if (execution.executionArn !== arn || typeof execution.status !== 'string') throw new Error('Invalid execution');
  return { status: execution.status as string, input: execution.input as string };
}

async function readMilestones(run: string, signal: AbortSignal, observe: (line: string) => void) {
  const child = Bun.spawn(['uv', 'run', '--no-sync', 'python', '-u',
    'skills/load-monitoring/scripts/monitoring.py', 'stream', '--run', run],
  { cwd: root, stdout: 'pipe', stderr: 'ignore', signal });
  const prefix = `LOAD_PROGRESS ${run}: `;
  let pending = '';
  for await (const chunk of child.stdout.pipeThrough(new TextDecoderStream())) {
    const lines = (pending + chunk).split('\n');
    pending = lines.pop()!;
    for (const line of lines) if (line.startsWith(prefix)) observe(line.slice(prefix.length));
  }
  if (await child.exited) throw new Error('Relay stopped');
}

export async function chat(request: Request): Promise<Response> {
  const url = new URL(request.url);
  if (url.hostname !== '127.0.0.1' || request.headers.get('origin') !== url.origin) {
    return new Response('Same-origin loopback requests only.', { status: 403 });
  }
  let arn: unknown;
  try { ({ execution: arn } = await request.json()); } catch { /* invalid request */ }
  if (typeof arn !== 'string' || !executionPattern.test(arn)) {
    return new Response('Paste the load\'s execution ARN, as its start printed it.', { status: 400 });
  }
  const id = arn;
  const local = id.includes(':execution:edgartools-load:');
  const first = await describe(id, local, request.signal).catch(() => null);
  if (!first) return new Response('Execution could not be read. Check the ARN and read access.', { status: 502 });
  let input;
  try { input = JSON.parse(first.input); } catch { /* unsupported execution input */ }
  // An AWS run takes its label from the execution's name and is no plan, unless its input says otherwise.
  if (input && !local) input = { run: id.split(':').at(-1), plan: false, ...input };
  const run = input?.run;
  if (typeof run !== 'string' || !/^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$/.test(run) || input.plan !== false) {
    return new Response('This execution is not a load launched with a supported RUN label.', { status: 422 });
  }

  return createUIMessageStreamResponse({ stream: createUIMessageStream<LoadMessage>({
    onError: () => 'Load updates disconnected. Reattach to the execution to check its status.',
    async execute({ writer }) {
      const stop = new AbortController();
      const signal = AbortSignal.any([request.signal, stop.signal]);
      const milestones: string[] = [];
      const send = (state: Progress['state'], summary: string) => writer.write({
        type: 'data-run-progress', id, data: { run, where: local ? 'Local' : 'AWS', state, summary, milestones: [...milestones] },
      });
      writer.write({ type: 'start' });
      const end = Object.hasOwn(terminal, first.status) ? terminal[first.status] : undefined;
      if (end) { send(...end); return; }
      if (first.status !== 'RUNNING') { send('Status unavailable', 'The execution state is not recognized.'); return; }
      send('Running', 'Execution started. Waiting for the first verified monitoring update.');
      const relay = readMilestones(run, signal, (line) => {
        if (signal.aborted) return;
        milestones.push(line);
        if (milestones.length > 25) milestones.shift();
        if (line.startsWith('status unavailable')) send('Monitoring unavailable', line);
        else if (line.startsWith('COMPLETE')) send('Running', 'The exporter reports the finish marker. Waiting for Step Functions to confirm.');
        else send('Running', line);
      }).catch(() => {
        if (!signal.aborted) send('Monitoring unavailable', 'The monitoring relay stopped. Execution status is still being checked.');
      });
      try {
        let missed = 0;
        while (!signal.aborted) {
          await delay(15_000, undefined, { signal });
          const status = await describe(id, local, signal).then((value) => value.status).catch(() => null);
          if (signal.aborted) break;
          const end = status && Object.hasOwn(terminal, status) ? terminal[status] : undefined;
          if (end) { send(...end); break; }
          if (status === 'RUNNING') missed = 0;
          else if (++missed === 3) { send('Status unavailable', 'Could not verify the execution state. Reattach to check again.'); break; }
        }
      } catch (error) {
        if (!signal.aborted) throw error;
      } finally {
        stop.abort();
        await relay;
      }
    },
  }) });
}

if (import.meta.main) {
  const port = Number(process.env.PORT ?? 3038);
  const server = Bun.serve({ hostname: '127.0.0.1', port, idleTimeout: 0, routes: { '/': page, '/api/chat': { POST: chat } } });
  console.log(`Load chat: ${server.url.origin}`);
}
