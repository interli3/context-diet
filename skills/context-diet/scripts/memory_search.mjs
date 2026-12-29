#!/usr/bin/env node
/**
 * memory_search.mjs — Zero-dependency 4-tier local memory search.
 *
 * Searches in priority order without loading full files into model context:
 *   Tier 1: Global index (INDEX.md)
 *   Tier 2: Active project dossiers, handoff card, and archives
 *   Tier 3: Daily logs and zero-token blackbox index
 *   Tier 4: Optional local transcript JSONL directory (recent 50 sessions)
 *
 * Usage:
 *   node memory_search.mjs --root ./memory [--transcripts ./sessions] [--limit 8] <keyword1> [keyword2 ...]
 *
 * Environment fallbacks:
 *   CONTEXT_DIET_ROOT         Memory root directory (default: ./memory)
 *   CONTEXT_DIET_TRANSCRIPTS  Optional transcript directory
 */

import fs from 'node:fs';
import path from 'node:path';

function parseArgs(argv) {
  let root = process.env.CONTEXT_DIET_ROOT || path.resolve('memory');
  let transcripts = process.env.CONTEXT_DIET_TRANSCRIPTS || '';
  let limit = 8;
  const keywords = [];

  for (let i = 0; i < argv.length; i += 1) {
    const a = argv[i];
    if (a === '--root' && argv[i + 1]) {
      root = path.resolve(argv[i + 1]);
      i += 1;
    } else if (a === '--transcripts' && argv[i + 1]) {
      transcripts = path.resolve(argv[i + 1]);
      i += 1;
    } else if (a === '--limit' && argv[i + 1]) {
      limit = Math.max(1, Math.min(30, parseInt(argv[i + 1], 10) || 8));
      i += 1;
    } else if (!a.startsWith('--') && a.trim()) {
      keywords.push(a.trim());
    }
  }
  return { root, transcripts, limit, keywords };
}

function escapeRegExp(s) {
  return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

function makeSnippet(text, regex, radius = 72) {
  const clean = text.replace(/\s+/g, ' ').trim();
  regex.lastIndex = 0;
  const m = regex.exec(clean);
  if (!m) return clean.slice(0, 140);
  const start = Math.max(0, m.index - radius);
  const end = Math.min(clean.length, m.index + m[0].length + radius);
  return `${start > 0 ? '...' : ''}${clean.slice(start, end)}${end < clean.length ? '...' : ''}`;
}

function formatMtime(d) {
  return d.toISOString().slice(0, 16).replace('T', ' ');
}

function listMdRecursive(dirPath, maxDepth = 2) {
  if (!dirPath || !fs.existsSync(dirPath)) return [];
  const results = [];
  const walk = (cur, depth) => {
    for (const entry of fs.readdirSync(cur, { withFileTypes: true })) {
      const full = path.join(cur, entry.name);
      if (entry.isDirectory() && depth < maxDepth) {
        walk(full, depth + 1);
      } else if (entry.isFile() && /\.(md|txt)$/i.test(entry.name)) {
        const st = fs.statSync(full);
        if (st.size <= 512_000) results.push({ path: full, mtime: st.mtime });
      }
    }
  };
  walk(dirPath, 0);
  return results.sort((a, b) => b.mtime - a.mtime);
}

function searchMarkdownFiles(files, regex, limit) {
  const hits = [];
  for (const item of files) {
    if (!fs.existsSync(item.path)) continue;
    const lines = fs.readFileSync(item.path, 'utf8').split(/\r?\n/);
    for (let i = 0; i < lines.length; i += 1) {
      regex.lastIndex = 0;
      if (regex.test(lines[i])) {
        hits.push({
          file: item.path,
          line: i + 1,
          mtime: formatMtime(item.mtime),
          snippet: makeSnippet(lines[i], regex),
        });
        if (hits.length >= limit) return hits;
      }
    }
  }
  return hits;
}

function searchTranscripts(dirPath, regex, limit) {
  if (!dirPath || !fs.existsSync(dirPath)) return [];
  const candidates = [];
  const walk = (cur, depth) => {
    for (const entry of fs.readdirSync(cur, { withFileTypes: true })) {
      const full = path.join(cur, entry.name);
      if (entry.isDirectory() && depth < 3) {
        walk(full, depth + 1);
      } else if (entry.isFile() && entry.name.toLowerCase().endsWith('.jsonl')) {
        const st = fs.statSync(full);
        if (st.size <= 16 * 1024 * 1024) candidates.push({ path: full, mtime: st.mtime });
      }
    }
  };
  walk(dirPath, 0);
  candidates.sort((a, b) => b.mtime - a.mtime);

  const hits = [];
  for (const item of candidates.slice(0, 50)) {
    let fileHits = 0;
    const lines = fs.readFileSync(item.path, 'utf8').split(/\r?\n/);
    for (const raw of lines) {
      if (!raw.trim()) continue;
      let obj;
      try {
        obj = JSON.parse(raw);
      } catch {
        continue;
      }
      const text =
        typeof obj.content === 'string'
          ? obj.content
          : typeof obj.payload?.content === 'string'
            ? obj.payload.content
            : '';
      if (!text) continue;
      regex.lastIndex = 0;
      if (regex.test(text)) {
        hits.push({
          file: item.path,
          mtime: formatMtime(item.mtime),
          role: obj.type || obj.payload?.type || 'msg',
          snippet: makeSnippet(text, regex),
        });
        fileHits += 1;
        if (hits.length >= limit) return hits;
        if (fileHits >= 2) break;
      }
    }
  }
  return hits;
}

function printTier(label, hits, fmt) {
  console.log(`\n=== ${label} (${hits.length} hits) ===`);
  if (hits.length === 0) {
    console.log('(no match)');
    return;
  }
  hits.forEach((h, idx) => console.log(`${idx + 1}. ${fmt(h)}`));
}

function main() {
  const { root, transcripts, limit, keywords } = parseArgs(process.argv.slice(2));
  if (keywords.length === 0) {
    console.error('Usage: node memory_search.mjs --root <memory_dir> [--transcripts <dir>] [--limit 8] <keyword...>');
    process.exit(1);
  }

  const regex = new RegExp(keywords.map(escapeRegExp).join('|'), 'i');
  console.log(`Memory Root: ${root}`);
  console.log(`Keywords: ${keywords.join(' | ')}`);

  const indexCandidates = ['INDEX.md', '全局记忆与项目总览.md']
    .map((f) => path.join(root, f))
    .filter((p) => fs.existsSync(p))
    .map((p) => ({ path: p, mtime: fs.statSync(p).mtime }));
  printTier(
    'Tier 1: Global Index',
    searchMarkdownFiles(indexCandidates, regex, limit),
    (h) => `[L${h.line}] ${h.file}\n   ${h.snippet}`,
  );

  const handoffCandidates = ['HANDOFF.md', '当前交接单.md']
    .map((f) => path.join(root, f))
    .filter((p) => fs.existsSync(p))
    .map((p) => ({ path: p, mtime: fs.statSync(p).mtime }));
  const tier2Files = [
    ...listMdRecursive(path.join(root, 'projects')),
    ...listMdRecursive(path.join(root, '项目档案')),
    ...handoffCandidates,
    ...listMdRecursive(path.join(root, 'archive')),
    ...listMdRecursive(path.join(root, '旧档案箱')),
  ];
  printTier(
    'Tier 2: Project Dossiers / Handoff / Archive',
    searchMarkdownFiles(tier2Files, regex, limit),
    (h) => `[${h.mtime}] ${h.file}#L${h.line}\n   ${h.snippet}`,
  );

  const tier3Files = [
    ...listMdRecursive(path.join(root, 'logs')),
    ...listMdRecursive(path.join(root, '工作日志')),
  ];
  printTier(
    'Tier 3: Logs & Blackbox Index',
    searchMarkdownFiles(tier3Files, regex, limit),
    (h) => `[${h.mtime}] ${h.file}#L${h.line}\n   ${h.snippet}`,
  );

  if (transcripts) {
    printTier(
      'Tier 4: Local Transcripts (Recent 50)',
      searchTranscripts(transcripts, regex, limit),
      (h) => `[${h.mtime}] ${h.file} [${h.role}]\n   ${h.snippet}`,
    );
  }
}

main();
