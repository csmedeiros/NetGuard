#!/usr/bin/env node
import { spawn, spawnSync } from 'node:child_process';
import { existsSync, mkdirSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { parseArgs } from 'node:util';

const UNITS = { k: 1024, m: 1024 ** 2, g: 1024 ** 3 };

export function parseSize(text) {
  const match = /^(\d+)([kmg])$/i.exec(String(text).trim());
  if (!match) throw new Error(`memory must look like 256M or 1G, got "${text}"`);
  return Number(match[1]) * UNITS[match[2].toLowerCase()];
}

export function ffmpegArgs({ display, out, width, height, fps, threads }) {
  return [
    '-y', '-loglevel', 'error',
    '-f', 'x11grab', '-draw_mouse', '1',
    '-video_size', `${width}x${height}`,
    '-framerate', String(fps),
    '-i', display,
    '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '28', '-tune', 'stillimage',
    '-threads', String(threads),
    '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
    out,
  ];
}

export function systemdRunAvailable() {
  return spawnSync('systemd-run', ['--scope', '--quiet', '--collect', 'true'], { stdio: 'ignore' }).status === 0;
}

export function limitedCommand({ cmd, args, memory, cpu, systemdRun }) {
  if (!/^\d+%$/.test(cpu)) throw new Error(`cpu must be a percentage like 50%, got "${cpu}"`);
  const bytes = parseSize(memory);
  if (systemdRun) {
    return {
      cmd: 'systemd-run',
      args: ['--scope', '--quiet', '--collect', '-p', `MemoryMax=${memory}`, '-p', 'MemorySwapMax=0',
        '-p', `CPUQuota=${cpu}`, '--', cmd, ...args],
    };
  }
  return { cmd: 'prlimit', args: [`--as=${bytes}`, '--', 'nice', '-n', '15', cmd, ...args] };
}

function startXvfb({ width, height }) {
  return new Promise((done) => {
    const xvfb = spawn('Xvfb', ['-displayfd', '3', '-screen', '0', `${width}x${height}x24`, '-nolisten', 'tcp'], {
      stdio: ['ignore', 'ignore', 'pipe', 'pipe'],
    });
    const timer = setTimeout(() => { xvfb.kill('SIGKILL'); done({ error: 'Xvfb did not report a display in 10s' }); }, 10000);
    xvfb.stdio[3].once('data', (chunk) => { clearTimeout(timer); done({ xvfb, display: `:${String(chunk).trim()}` }); });
    xvfb.once('error', (error) => { clearTimeout(timer); done({ error: `Xvfb failed: ${error.message}` }); });
  });
}

const exited = (child) => new Promise((done) => {
  if (child.exitCode !== null || child.signalCode !== null) return done(child.exitCode);
  child.once('exit', (code) => done(code));
});

const sleep = (ms) => new Promise((done) => setTimeout(done, ms));

async function stopChild(child, signal, graceMs) {
  if (child.exitCode !== null || child.signalCode !== null) return;
  child.kill(signal);
  const timer = setTimeout(() => child.kill('SIGKILL'), graceMs);
  await exited(child);
  clearTimeout(timer);
}

function probeDuration(file) {
  const probe = spawnSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', file], {
    encoding: 'utf8',
  });
  const seconds = Number.parseFloat(probe.stdout);
  return Number.isFinite(seconds) ? seconds : 0;
}

export async function record({
  out, journey, journeyArgs = [], width = 1920, height = 1080, fps = 15, threads = 2,
  memory = '512M', cpu = '50%', journeyMemory = '2G', journeyCpu = '100%', maxSeconds = 600,
}) {
  const systemdRun = systemdRunAvailable();
  const limits = { memory, cpu, journeyMemory, journeyCpu, method: systemdRun ? 'systemd-run' : 'prlimit+nice' };
  const output = resolve(out);
  mkdirSync(dirname(output), { recursive: true });
  const screen = await startXvfb({ width, height });
  if (screen.error) return { ok: false, error: screen.error, limits };
  const grab = limitedCommand({
    cmd: 'ffmpeg', args: ffmpegArgs({ display: screen.display, out: output, width, height, fps, threads }), memory, cpu, systemdRun,
  });
  const ffmpeg = spawn(grab.cmd, grab.args, { stdio: ['ignore', 'ignore', 'inherit'] });
  await sleep(1000);
  const run = limitedCommand({
    cmd: process.execPath, args: [resolve(journey), ...journeyArgs], memory: journeyMemory, cpu: journeyCpu, systemdRun,
  });
  const child = spawn(run.cmd, run.args, {
    stdio: 'inherit',
    env: { ...process.env, DISPLAY: screen.display, RECORD_WIDTH: String(width), RECORD_HEIGHT: String(height) },
  });
  let deadline;
  const timeout = new Promise((done) => { deadline = setTimeout(() => done('max_seconds'), maxSeconds * 1000); });
  const stopReason = await Promise.race([
    exited(child).then(() => 'journey_exit'), exited(ffmpeg).then(() => 'ffmpeg_exit'), timeout,
  ]);
  clearTimeout(deadline);
  await stopChild(child, 'SIGTERM', 5000);
  await stopChild(ffmpeg, 'SIGINT', 15000);
  await stopChild(screen.xvfb, 'SIGTERM', 5000);
  const durationSeconds = existsSync(output) ? probeDuration(output) : 0;
  const journeyExitCode = child.exitCode;
  const ok = stopReason === 'journey_exit' && journeyExitCode === 0 && durationSeconds > 0;
  const error = ok ? undefined : `stop=${stopReason} journeyExit=${journeyExitCode} duration=${durationSeconds}`;
  return { ok, error, out: output, durationSeconds, journeyExitCode, stopReason, limits, display: screen.display };
}

async function main() {
  const { values, positionals } = parseArgs({
    allowPositionals: true,
    options: {
      out: { type: 'string' }, journey: { type: 'string' }, width: { type: 'string', default: '1920' },
      height: { type: 'string', default: '1080' }, fps: { type: 'string', default: '15' },
      threads: { type: 'string', default: '2' }, memory: { type: 'string', default: '512M' },
      cpu: { type: 'string', default: '50%' }, 'journey-memory': { type: 'string', default: '2G' },
      'journey-cpu': { type: 'string', default: '100%' }, 'max-seconds': { type: 'string', default: '600' },
    },
  });
  if (!values.out || !values.journey) {
    console.error('usage: record.mjs --out take.mp4 --journey journey.mjs [--memory 512M --cpu 50%] [-- journey args]');
    process.exit(2);
  }
  const result = await record({
    out: values.out, journey: values.journey, journeyArgs: positionals,
    width: Number(values.width), height: Number(values.height), fps: Number(values.fps), threads: Number(values.threads),
    memory: values.memory, cpu: values.cpu, journeyMemory: values['journey-memory'], journeyCpu: values['journey-cpu'],
    maxSeconds: Number(values['max-seconds']),
  });
  console.log(JSON.stringify(result));
  process.exit(result.ok ? 0 : 1);
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? '').href) await main();
