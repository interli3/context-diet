#!/usr/bin/env node
/**
 * memory_guard_hook.mjs — Optional zero-dependency hook template for hook-capable agents.
 *
 * Modes:
 *   node memory_guard_hook.mjs session-start   # Inject compact L1 INDEX.md once at startup
 *   node memory_guard_hook.mjs stop            # Append 1-line zero-token blackbox entry + one-shot memory reminder
 *
 * Configuration via environment variables:
 *   CONTEXT_DIET_ROOT       Memory root directory (default: ./memory)
 *   CONTEXT_DIET_INDEX      Path to L1 index file (default: <ROOT>/INDEX.md)
 *   CONTEXT_DIET_REMIND     Set to "0" to disable Stop memory-update reminder (blackbox stays on)
 */

import fs from 'node:fs';
import path from 'node:path';

const MEMORY_ROOT = path.resolve(process.env.CONTEXT_DIET_ROOT || 'memory');
const INDEX_PATH = path.resolve(process.env.CONTEXT_DIET_INDEX || path.join(MEMORY_ROOT, 'INDEX.md'));
const LOG_DIR = path.join(MEMORY_ROOT, 'logs');
const BLACKBOX_STATE_PATH = path.join(LOG_DIR, '.blackbox_state.json');
const REMIND_ENABLED = process.env.CONTEXT_DIET_REMIND !== '0';

const SUBSTANTIVE_CMD_RE =
  /\b(?:npm|pip|uv|python|node|git\s+(?:commit|push|merge|checkout)|install|uninstall)\b|\.py\b|\.mjs\b/i;

function readStdin() {
  return new Promise((resolve) => {
    let data = '';
    let settled = false;
    const done = () => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      resolve(data);
    };
    const timer = setTimeout(done, 800);
    if (typeof timer.unref === 'function') timer.unref();
    process.stdin.setEncoding('utf8');
    process.stdin.on('data', (c) => {
      data += c;
    });
    process.stdin.on('end', done);
    process.stdin.on('error', done);
  });
}

function readJsonSafe(filePath, fallback) {
  try {
    if (!fs.existsSync(filePath)) return fallback;
    return JSON.parse(fs.readFileSync(filePath, 'utf8'));
  } catch {
    return fallback;
  }
}

function writeJsonSafe(filePath, data) {
  try {
    fs.mkdirSync(path.dirname(filePath), { recursive: true });
    fs.writeFileSync(filePath, JSON.stringify(data, null, 2), 'utf8');
  } catch {
    // Non-blocking: hook state persistence errors never interrupt the agent.
  }
}

function utcStamp() {
  const iso = new Date().toISOString();
  return { ym: iso.slice(0, 7), stamp: iso.slice(0, 16).replace('T', ' ') + 'Z' };
}

function cleanUserText(raw) {
  return String(raw || '')
    .replace(/<ADDITIONAL_METADATA>[\s\S]*/g, '')
    .replace(/<\/?USER_REQUEST>/g, '')
    .replace(/\s+/g, ' ')
    .trim();
}

function parseTranscript(transcriptPath) {
  const out = { lastUserStepIdx: -1, lastUserText: '', userTurnCount: 0, toolCalls: [] };
  if (!transcriptPath || !fs.existsSync(transcriptPath)) return out;

  const entries = [];
  for (const rawLine of fs.readFileSync(transcriptPath, 'utf8').split(/\r?\n/)) {
    const line = rawLine.replace(/^\uFEFF/, '').trim();
    if (!line) continue;
    try {
      const obj = JSON.parse(line);
      entries.push(obj);
      if (obj.type === 'USER_INPUT' && typeof obj.step_index === 'number') {
        out.userTurnCount += 1;
        if (obj.step_index >= out.lastUserStepIdx) {
          out.lastUserStepIdx = obj.step_index;
          out.lastUserText = cleanUserText(obj.content || '');
        }
      }
    } catch {
      // Skip malformed lines.
    }
  }

  if (out.lastUserStepIdx < 0) return out;
  for (const obj of entries) {
    if (typeof obj.step_index !== 'number' || obj.step_index <= out.lastUserStepIdx) continue;
    if (Array.isArray(obj.tool_calls)) {
      for (const tc of obj.tool_calls) {
        if (tc && tc.name) {
          out.toolCalls.push({
            name: String(tc.name),
            args: tc.args && typeof tc.args === 'object' ? tc.args : {},
          });
        }
      }
    }
  }
  return out;
}

function recordBlackbox(payload, parsed) {
  try {
    const cid = payload.conversationId || '';
    if (!cid || parsed.lastUserStepIdx < 0) return;
    if (payload.terminationReason !== 'NO_TOOL_CALL') return;

    const qText = cleanUserText(payload.lastUserInput || '') || parsed.lastUserText;
    if (qText.length < 4) return;
    if (parsed.toolCalls.length === 0 && parsed.userTurnCount > 1) return;

    const key = `${cid}:${parsed.lastUserStepIdx}`;
    const state = readJsonSafe(BLACKBOX_STATE_PATH, { keys: [] });
    const keys = Array.isArray(state.keys) ? state.keys : [];
    if (keys.includes(key)) return;

    const { ym, stamp } = utcStamp();
    const indexPath = path.join(LOG_DIR, `blackbox_${ym}.md`);
    fs.mkdirSync(LOG_DIR, { recursive: true });
    if (!fs.existsSync(indexPath)) {
      fs.writeFileSync(
        indexPath,
        `# ${ym} Blackbox Interaction Index (Zero-Token Local Log)\n\n` +
          `> Cold lookup only. Never auto-load into model context.\n\n`,
        'utf8',
      );
    }

    const qShort = qText.length > 72 ? `${qText.slice(0, 72)}...` : qText;
    const tools = [...new Set(parsed.toolCalls.map((t) => t.name))].slice(0, 6).join(', ') || 'chat';
    fs.appendFileSync(indexPath, `- [${stamp}] (\`${cid.slice(0, 8)}\`) | Q: ${qShort} | Tools: ${tools}\n`, 'utf8');

    keys.push(key);
    writeJsonSafe(BLACKBOX_STATE_PATH, { keys: keys.slice(-500) });
  } catch {
    // Never block agent response on logging error.
  }
}

function isUnderDir(filePath, dirPath) {
  if (!filePath) return false;
  const rel = path.relative(dirPath, path.resolve(filePath));
  return rel !== '' && !rel.startsWith('..') && !path.isAbsolute(rel);
}

function handleSessionStart() {
  if (!fs.existsSync(INDEX_PATH)) return {};
  const content = fs.readFileSync(INDEX_PATH, 'utf8').trim();
  if (!content) return {};
  return {
    injectSteps: [
      {
        systemMessage: {
          systemMessage:
            '[context-diet] Compact L1 Project Index loaded. Open ONLY the single project dossier relevant to this task:\n\n' +
            content,
        },
      },
    ],
  };
}

function handleStop(payload) {
  const allow = { decision: '' };
  const parsed = parseTranscript(payload.transcriptPath);
  recordBlackbox(payload, parsed);

  if (!REMIND_ENABLED) return allow;
  if (payload.terminationReason !== 'NO_TOOL_CALL') return allow;
  if (payload.fullyIdle === false || payload.continuationActive === true) return allow;
  if (parsed.lastUserStepIdx < 0 || parsed.toolCalls.length === 0) return allow;

  const updatedMemory = parsed.toolCalls.some((tc) => {
    if (tc.name !== 'write_file' && tc.name !== 'edit_file') return false;
    const target = String(tc.args.Path || tc.args.path || '');
    return isUnderDir(target, MEMORY_ROOT);
  });
  if (updatedMemory) return allow;

  const didSubstantive = parsed.toolCalls.some((tc) => {
    if (tc.name === 'write_file' || tc.name === 'edit_file') {
      const target = String(tc.args.Path || tc.args.path || '');
      return Boolean(target) && !isUnderDir(target, MEMORY_ROOT);
    }
    if (tc.name === 'run_command') {
      const cmd = String(tc.args.CommandLine || tc.args.commandLine || '');
      return SUBSTANTIVE_CMD_RE.test(cmd);
    }
    return false;
  });
  if (!didSubstantive) return allow;

  // One-shot guard per turn to prevent infinite Stop loops.
  const turnKey = `${payload.conversationId || 'unknown'}:${parsed.lastUserStepIdx}`;
  const statePath = path.join(LOG_DIR, '.memory_guard_state.json');
  const state = readJsonSafe(statePath, { keys: [] });
  const keys = Array.isArray(state.keys) ? state.keys : [];
  if (keys.includes(turnKey)) return allow;

  keys.push(turnKey);
  writeJsonSafe(statePath, { keys: keys.slice(-200) });

  return {
    decision: 'continue',
    reason:
      '[context-diet memory check] Substantive edits/commands ran without updating a project dossier or handoff card. ' +
      'If this turn produced lasting changes, decisions, or new deliverables, re-read the latest memory file first, apply an incremental update, ' +
      'and add a one-line confirmation without repeating your answer. Otherwise briefly confirm no memory update is needed.',
  };
}

async function main() {
  const mode = process.argv[2];
  const raw = (await readStdin()).replace(/^\uFEFF/, '');
  let payload = {};
  try {
    if (raw.trim()) payload = JSON.parse(raw);
  } catch {
    payload = {};
  }

  if (mode === 'session-start') {
    process.stdout.write(JSON.stringify(handleSessionStart()));
  } else if (mode === 'stop') {
    process.stdout.write(JSON.stringify(handleStop(payload)));
  } else {
    process.stdout.write('{}');
  }
}

main().catch(() => {
  process.stdout.write(process.argv[2] === 'stop' ? '{"decision":""}' : '{}');
});
