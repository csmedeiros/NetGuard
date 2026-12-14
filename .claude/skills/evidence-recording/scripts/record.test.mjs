import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { parseSize, ffmpegArgs, limitedCommand, record } from './record.mjs';

const has = (bin) => spawnSync('which', [bin]).status === 0;
const canRecord = has('Xvfb') && has('ffmpeg') && has('ffprobe');

function journeyFile(source) {
  const dir = mkdtempSync(join(tmpdir(), 'ffrec-'));
  const journey = join(dir, 'journey.mjs');
  writeFileSync(journey, source);
  return { journey, out: join(dir, 'take.mp4') };
}

test('parseSize converts K, M and G suffixes to bytes and rejects junk', () => {
  assert.equal(parseSize('512M'), 512 * 1024 ** 2);
  assert.equal(parseSize('1G'), 1024 ** 3);
  assert.equal(parseSize('64k'), 64 * 1024);
  assert.throws(() => parseSize('lots'), /memory/);
});

test('ffmpegArgs grabs the whole display with a capped encoder thread count', () => {
  const args = ffmpegArgs({ display: ':199', out: '/tmp/x.mp4', width: 1280, height: 720, fps: 15, threads: 2 });
  const at = (flag) => args[args.indexOf(flag) + 1];
  assert.equal(at('-f'), 'x11grab');
  assert.equal(at('-i'), ':199');
  assert.equal(at('-video_size'), '1280x720');
  assert.equal(at('-framerate'), '15');
  assert.equal(at('-threads'), '2');
  assert.equal(args.at(-1), '/tmp/x.mp4');
});

test('limitedCommand wraps the process in a systemd scope with memory and CPU caps when available', () => {
  const { cmd, args } = limitedCommand({ cmd: 'ffmpeg', args: ['-y'], memory: '256M', cpu: '50%', systemdRun: true });
  assert.equal(cmd, 'systemd-run');
  assert.ok(args.includes('MemoryMax=256M'));
  assert.ok(args.includes('MemorySwapMax=0'));
  assert.ok(args.includes('CPUQuota=50%'));
  assert.deepEqual(args.slice(args.indexOf('--') + 1), ['ffmpeg', '-y']);
});

test('limitedCommand falls back to prlimit and nice when systemd-run is unavailable', () => {
  const { cmd, args } = limitedCommand({ cmd: 'ffmpeg', args: ['-y'], memory: '256M', cpu: '50%', systemdRun: false });
  assert.equal(cmd, 'prlimit');
  assert.ok(args.includes(`--as=${256 * 1024 ** 2}`));
  assert.deepEqual(args.slice(args.indexOf('nice')), ['nice', '-n', '15', 'ffmpeg', '-y']);
});

test('limitedCommand rejects a CPU quota that is not a percentage', () => {
  assert.throws(() => limitedCommand({ cmd: 'ffmpeg', args: [], memory: '256M', cpu: '2', systemdRun: true }), /cpu/);
});

test('record captures a playable MP4 while the journey runs and reports the limits used', { skip: !canRecord }, async () => {
  const { journey, out } = journeyFile('if (!process.env.DISPLAY) process.exit(3); await new Promise((r) => setTimeout(r, 2500));\n');
  const result = await record({ out, journey, width: 640, height: 360, fps: 10, memory: '256M', cpu: '50%' });
  assert.equal(result.ok, true, result.error);
  assert.equal(result.journeyExitCode, 0);
  assert.equal(result.limits.memory, '256M');
  assert.ok(result.durationSeconds >= 1.5, `duration ${result.durationSeconds}`);
});

test('record runs ffmpeg and the journey inside cgroups with the requested caps', { skip: !canRecord || !has('systemd-run') }, async () => {
  const { journey, out } = journeyFile(`
import { readFileSync } from 'node:fs';
const cg = readFileSync('/proc/self/cgroup', 'utf8').trim().split('::')[1];
const read = (file) => readFileSync('/sys/fs/cgroup' + cg + '/' + file, 'utf8').trim();
process.exit(read('memory.max') === String(768 * 1024 ** 2) && read('cpu.max').startsWith('70000 ') ? 0 : 4);
`);
  const result = await record({ out, journey, width: 640, height: 360, fps: 10, journeyMemory: '768M', journeyCpu: '70%' });
  assert.equal(result.limits.method, 'systemd-run');
  assert.equal(result.journeyExitCode, 0);
});

test('record fails and still finalizes the video when the journey exits non-zero', { skip: !canRecord }, async () => {
  const { journey, out } = journeyFile('await new Promise((r) => setTimeout(r, 1500)); process.exit(7);\n');
  const result = await record({ out, journey, width: 640, height: 360, fps: 10 });
  assert.equal(result.ok, false);
  assert.equal(result.journeyExitCode, 7);
  assert.ok(result.durationSeconds > 0);
});

test('record stops the grab at maxSeconds and kills a journey that outlives it', { skip: !canRecord }, async () => {
  const { journey, out } = journeyFile('await new Promise((r) => setTimeout(r, 60000));\n');
  const started = Date.now();
  const result = await record({ out, journey, width: 640, height: 360, fps: 10, maxSeconds: 3 });
  assert.equal(result.ok, false);
  assert.equal(result.stopReason, 'max_seconds');
  assert.ok(Date.now() - started < 20000);
});

test('record keeps frames from a journey that finishes right away', { skip: !canRecord }, async () => {
  const { journey, out } = journeyFile('process.exit(0);\n');
  const result = await record({ out, journey, width: 640, height: 360, fps: 10 });
  assert.equal(result.ok, true, result.error);
  assert.ok(result.durationSeconds > 0);
});
