#!/usr/bin/env node
/**
 * Automated tests for memory_search.mjs and memory_guard_hook.mjs.
 */

import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, '..');
const SEARCH_SCRIPT = path.join(REPO_ROOT, 'skills', 'context-diet', 'scripts', 'memory_search.mjs');
const HOOK_SCRIPT = path.join(REPO_ROOT, 'skills', 'context-diet', 'scripts', 'memory_guard_hook.mjs');

const tmpRoot = fs.mkdtempSync(path.join(os.tmpdir(), 'context-diet-test-'));

try {
  const memDir = path.join(tmpRoot, 'memory');
  fs.mkdirSync(path.join(memDir, 'projects'), { recursive: true });
  fs.mkdirSync(path.join(memDir, 'logs'), { recursive: true });
  fs.mkdirSync(path.join(tmpRoot, 'transcripts'), { recursive: true });

  fs.writeFileSync(path.join(memDir, 'INDEX.md'), '# Index\n| Demo | Active | projects/demo.md |\n', 'utf8');
  fs.writeFileSync(path.join(memDir, 'projects', 'demo.md'), 'Effective-Decision: D09\nLighting locked.\n', 'utf8');
  fs.writeFileSync(path.join(memDir, 'logs', 'blackbox_2026-01.md'), '- [2026-01-10] Q: check lighting D09\n', 'utf8');

  const transcriptPath = path.join(tmpRoot, 'transcripts', 'conv-001.jsonl');
  fs.writeFileSync(
    transcriptPath,
    [
      JSON.stringify({ type: 'USER_INPUT', step_index: 0, content: 'Update build script for D09 lighting' }),
      JSON.stringify({
        type: 'TOOL_CALL',
        step_index: 1,
        tool_calls: [{ name: 'edit_file', args: { Path: path.join(tmpRoot, 'src', 'app.js') } }],
      }),
    ].join('\n') + '\n',
    'utf8',
  );

  // 1. Test 4-tier search
  const sRes = spawnSync(
    process.execPath,
    [SEARCH_SCRIPT, '--root', memDir, '--transcripts', path.join(tmpRoot, 'transcripts'), 'D09'],
    { encoding: 'utf8' },
  );
  assert.equal(sRes.status, 0, sRes.stderr);
  assert.match(sRes.stdout, /Tier 2:.*\(1 hits\)/);
  assert.match(sRes.stdout, /Tier 3:.*\(1 hits\)/);
  assert.match(sRes.stdout, /Tier 4:.*\(1 hits\)/);

  // 2. Test SessionStart hook
  const env = { ...process.env, CONTEXT_DIET_ROOT: memDir };
  const hStart = spawnSync(process.execPath, [HOOK_SCRIPT, 'session-start'], {
    input: JSON.stringify({ conversationId: 'conv-001' }),
    encoding: 'utf8',
    env,
  });
  assert.equal(hStart.status, 0, hStart.stderr);
  const startJson = JSON.parse(hStart.stdout);
  assert.match(startJson.injectSteps[0].systemMessage.systemMessage, /Demo \| Active/);

  // 3. Test Stop hook (first stop triggers one-shot reminder + writes blackbox)
  const stopPayload = JSON.stringify({
    conversationId: 'conv-001',
    transcriptPath,
    terminationReason: 'NO_TOOL_CALL',
    fullyIdle: true,
    continuationActive: false,
  });
  const hStop1 = spawnSync(process.execPath, [HOOK_SCRIPT, 'stop'], {
    input: stopPayload,
    encoding: 'utf8',
    env,
  });
  assert.equal(hStop1.status, 0, hStop1.stderr);
  const stopJson1 = JSON.parse(hStop1.stdout);
  assert.equal(stopJson1.decision, 'continue');
  assert.match(stopJson1.reason, /context-diet memory check/);

  // 4. Second stop on same turn must allow (no infinite loop)
  const hStop2 = spawnSync(process.execPath, [HOOK_SCRIPT, 'stop'], {
    input: stopPayload,
    encoding: 'utf8',
    env,
  });
  assert.equal(hStop2.status, 0, hStop2.stderr);
  assert.equal(JSON.parse(hStop2.stdout).decision, '');

  // 5. Verify blackbox entry written exactly once
  const bbFiles = fs.readdirSync(path.join(memDir, 'logs')).filter((f) => f.startsWith('blackbox_') && f.endsWith('.md'));
  const combined = bbFiles.map((f) => fs.readFileSync(path.join(memDir, 'logs', f), 'utf8')).join('\n');
  const matches = combined.match(/conv-001/g) || [];
  assert.equal(matches.length, 1, 'Blackbox should deduplicate identical turns');

  console.log('ALL 5 NODE TESTS PASSED: 4-tier search, session-start, stop one-shot reminder, no-loop guard, blackbox dedup');
} finally {
  fs.rmSync(tmpRoot, { recursive: true, force: true });
}
