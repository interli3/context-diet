"""context_brief.py — Local, offline, explicit-input helper for context-diet.

Python 3.10+ (Pillow is required only for the `sheet` subcommand).
Zero network calls, zero auto-discovery of unrelated directories.

Subcommands:
  start  --source <authoritative.md> <handoff.md>
  find   "<terms>" <doc1.md> [doc2.md ...]
  sheet  [--width 480|640|960] <out.jpg> <frame1.png> [frame2.png ...]
  audit  [--results accepted.json] <session1.jsonl> [session2.jsonl ...]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

MAX_STDOUT_BYTES = 8192
MAX_HANDOFF_BYTES = 8192
MAX_HANDOFF_LINES = 40
MAX_FIND_FILES = 6
MAX_FIND_FILE_BYTES = 512_000
MAX_FIND_HITS = 8

# Supports both Chinese and English single-page handoff field names.
FIELD_ALIASES: dict[str, str] = {
    "status": "status",
    "状态": "status",
    "prohibitions": "prohibitions",
    "禁令": "prohibitions",
    "review": "review",
    "审核": "review",
    "next": "next",
    "下一步": "next",
    "decision": "decision",
    "决定": "decision",
    "source-sha256": "source_sha256",
    "正文指纹": "source_sha256",
}
REQUIRED_FIELDS = ("status", "prohibitions", "review", "next", "decision", "source_sha256")
PLACEHOLDER_VALUES = {"", "tbd", "todo", "待填", "…", "..."}
DECISION_PREFIXES = ("effective-decision:", "effective decision:", "生效决定:", "生效决定：")


def _file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def search_docs(paths: list[Path], query: str) -> list[str]:
    terms = query.casefold().split()
    if not terms or len(paths) > MAX_FIND_FILES or len(query) > 60:
        raise ValueError("Require 1-6 Markdown/text files and a 1-60 character query")
    hits: list[str] = []
    for path in paths:
        if path.suffix.lower() not in (".md", ".txt") or path.stat().st_size > MAX_FIND_FILE_BYTES:
            raise ValueError(f"Only small Markdown/text files (<=500 KB) allowed: {path.name}")
        for lineno, line in enumerate(path.read_text("utf-8-sig").splitlines(), 1):
            lowered = line.casefold()
            if not all(term in lowered for term in terms):
                continue
            pos = lowered.find(terms[0])
            snippet = line[max(0, pos - 36) : pos + len(query) + 54]
            hits.append(f"{path}:{lineno}  {snippet}")
            if len(hits) == MAX_FIND_HITS:
                return hits + ["Hit limit reached (8); narrow your query or file list"]
    return hits or ["No match found (do not assume absence without checking archives)"]


def validate_handoff(card: Path, source: Path) -> list[str]:
    if card.suffix.lower() != ".md" or card.stat().st_size > MAX_HANDOFF_BYTES:
        raise ValueError("Handoff must be a single Markdown file <= 8 KiB")
    if source.suffix.lower() != ".md" or source.samefile(card):
        raise ValueError("Authoritative --source must be a distinct Markdown file")

    raw_lines = card.read_text("utf-8-sig").splitlines()
    numbered = [f"{card}:{i} {s}" for i, s in enumerate(raw_lines, 1) if s.strip()]
    if not numbered or len(numbered) > MAX_HANDOFF_LINES:
        raise ValueError(f"Handoff must contain 1-{MAX_HANDOFF_LINES} non-empty lines")

    fields: dict[str, str] = {}
    for line in raw_lines:
        normalized = line.replace("：", ":", 1)
        raw_key, sep, val = normalized.partition(":")
        if not sep:
            continue
        canonical = FIELD_ALIASES.get(raw_key.strip().casefold())
        if canonical:
            if canonical in fields:
                raise ValueError(f"Duplicate handoff field: {canonical}")
            fields[canonical] = val.strip()

    for req in REQUIRED_FIELDS:
        val = fields.get(req, "")
        if val.casefold() in PLACEHOLDER_VALUES:
            raise ValueError(f"Missing or placeholder handoff field: {req}")

    actual_sha = _file_sha256(source)
    expected_sha = fields["source_sha256"].lower()
    if actual_sha != expected_sha:
        raise ValueError("Authoritative source SHA-256 changed; pause and reconcile before continuing")

    latest_decision = ""
    for line in source.read_text("utf-8-sig").splitlines():
        stripped = line.strip()
        lowered = stripped.casefold()
        for prefix in DECISION_PREFIXES:
            if lowered.startswith(prefix):
                latest_decision = stripped[len(prefix) :].strip()
                break

    if not latest_decision or latest_decision != fields["decision"]:
        raise ValueError("Authoritative Effective-Decision marker is missing or does not match handoff")

    return numbered


def audit_sessions(paths: list[Path], results_path: Path | None) -> dict:
    calls: dict[str, str | None] = {}
    sessions: set[str] = set()
    first_observed: list[int | None] = []
    seen_outputs: set[str] = set()
    unique_images: set[bytes] = set()
    pre_first_images: list[int] = []
    pre_first_image_bytes: list[int] = []
    pre_first_events: list[int] = []
    tool_counts: Counter[str] = Counter()

    totals: dict[str, int] = {
        "images_raw": 0,
        "image_bytes": 0,
        "unique_image_bytes": 0,
        "wait_calls": 0,
        "short_wait_le_5s": 0,
        "wait_1s": 0,
        "wait_unknown": 0,
        "spawn_none": 0,
        "spawn_omitted": 0,
        "spawn_other": 0,
        "invalid_args": 0,
        "calls_raw": 0,
        "input": 0,
        "cached": 0,
        "output": 0,
        "increments": 0,
        "resets": 0,
        "duplicate_calls": 0,
        "conflicts": 0,
        "missing_call_ids": 0,
        "missing_output_ids": 0,
        "unlinked_output_bytes": 0,
        "compact_rows": 0,
        "raw_output_bytes": 0,
    }

    img_re = re.compile(rb"data:image/[\w.+-]+;base64,([A-Za-z0-9+/=]+)")

    for path in paths:
        if path.suffix.lower() != ".jsonl":
            raise ValueError(f"Only JSONL session logs supported: {path.name}")
        prev = (0, 0, 0)
        started = False
        pre_first_images.append(0)
        pre_first_image_bytes.append(0)
        pre_first_events.append(0)

        with path.open("rb") as f:
            meta = json.loads(next(f))
            sid = (meta.get("payload") or {}).get("id")
            if meta.get("type") != "session_meta" or not sid or sid in sessions:
                raise ValueError("Missing session_meta header or duplicate session ID")
            sessions.add(sid)

            for line in f:
                if not line.strip():
                    continue
                event = json.loads(line)
                p = event.get("payload") or {}
                t = p.get("type")

                if not started and not (t == "token_count" and p.get("info")):
                    pre_first_events[-1] += 1

                if b"data:image/" in line:
                    for m in img_re.finditer(line):
                        data = m.group(1)
                        digest = hashlib.sha256(data).digest()
                        totals["images_raw"] += 1
                        totals["image_bytes"] += len(data)
                        if not started:
                            pre_first_images[-1] += 1
                            pre_first_image_bytes[-1] += len(data)
                        if digest not in unique_images:
                            unique_images.add(digest)
                            totals["unique_image_bytes"] += len(data)

                if event.get("type") == "compacted" or t == "context_compacted":
                    totals["compact_rows"] += 1

                if t in ("function_call", "custom_tool_call", "function_call_output", "custom_tool_call_output"):
                    is_out = t.endswith("_output")
                    if not is_out:
                        totals["calls_raw"] += 1
                    call_id = p.get("call_id")
                    if not call_id:
                        if is_out:
                            totals["missing_output_ids"] += 1
                            totals["unlinked_output_bytes"] += len(line)
                        else:
                            totals["missing_call_ids"] += 1
                        continue
                    if is_out:
                        if call_id not in seen_outputs:
                            seen_outputs.add(call_id)
                            totals["raw_output_bytes"] += len(line)
                    elif call_id in calls:
                        totals["duplicate_calls"] += 1
                        totals["conflicts"] += int(calls[call_id] != p.get("name"))
                    else:
                        name = p.get("name")
                        calls[call_id] = name
                        if name:
                            tool_counts[name] += 1
                        if name in ("wait", "spawn_agent"):
                            raw_args = p.get("arguments", p.get("input"))
                            if name == "wait":
                                totals["wait_calls"] += 1
                            try:
                                parsed_args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
                                if not isinstance(parsed_args, dict):
                                    raise ValueError()
                            except ValueError:
                                totals["invalid_args"] += 1
                                continue
                            if name == "wait":
                                ms = parsed_args.get("yield_time_ms")
                                if type(ms) not in (int, float) or ms < 0:
                                    totals["wait_unknown"] += 1
                                else:
                                    totals["short_wait_le_5s"] += int(ms <= 5000)
                                    totals["wait_1s"] += int(ms == 1000)
                            else:
                                if "fork_turns" not in parsed_args:
                                    totals["spawn_omitted"] += 1
                                elif parsed_args["fork_turns"] == "none":
                                    totals["spawn_none"] += 1
                                else:
                                    totals["spawn_other"] += 1

                if t != "token_count" or not p.get("info"):
                    continue
                info = p["info"]
                u = info.get("total_token_usage") or {}
                now = (u.get("input_tokens"), u.get("cached_input_tokens"), u.get("output_tokens"))
                if any(type(n) is not int or n < 0 for n in now) or now[1] > now[0]:
                    raise ValueError("Invalid token usage record")
                if now == prev:
                    continue
                if not started:
                    first_observed.append((info.get("last_token_usage") or {}).get("input_tokens"))
                    started = True
                delta = tuple(a - b for a, b in zip(now, prev))
                prev = now
                if min(delta) < 0 or delta[1] > delta[0]:
                    totals["resets"] += 1
                    continue
                totals["input"] += delta[0]
                totals["cached"] += delta[1]
                totals["output"] += delta[2]
                totals["increments"] += 1

        if not started:
            first_observed.append(None)

    accepted: int | None = None
    if results_path:
        docs = json.loads(results_path.read_text("utf-8-sig"))
        if not isinstance(docs, list):
            raise ValueError("Results file must be a JSON array")
        status_map: dict[str, bool] = {}
        for item in docs:
            item_id = item.get("id")
            item_ok = item.get("accepted")
            if not isinstance(item_id, str) or not item_id.strip() or type(item_ok) is not bool:
                raise ValueError("Invalid deliverable item in results JSON")
            if item_id in status_map and status_map[item_id] != item_ok:
                raise ValueError(f"Conflicting acceptance status for deliverable: {item_id}")
            status_map[item_id] = item_ok
        accepted = sum(status_map.values())

    return {
        **totals,
        "uncached": totals["input"] - totals["cached"],
        "calls_unique_id": len(calls),
        "tool_top5": tool_counts.most_common(5),
        "images_unique": len(unique_images),
        "pre_first_turn_images": pre_first_images,
        "pre_first_image_bytes": pre_first_image_bytes,
        "pre_first_events": pre_first_events,
        "high_start_sessions_ge_100k": sum((x or 0) >= 100_000 for x in first_observed),
        "initial_observed": first_observed,
        "declared_accepted": accepted,
    }


def _find_cjk_font():
    from PIL import ImageFont

    windir = Path(os.getenv("WINDIR", "C:/Windows"))
    candidates = [
        windir / "Fonts/msyh.ttc",
        windir / "Fonts/simhei.ttf",
        Path("/System/Library/Fonts/PingFang.ttc"),
        Path("/System/Library/Fonts/STHeiti Medium.ttc"),
        Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
        Path("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    ]
    for font_path in candidates:
        if font_path.is_file():
            try:
                return ImageFont.truetype(str(font_path), 20), True
            except OSError:
                continue
    return ImageFont.load_default(), False


def _format_tile_label(index_num: int, stem: str, max_chars: int, supports_unicode: bool) -> str:
    prefix = f"#{index_num} "
    if not supports_unicode:
        ascii_stem = "".join(ch if ch.isascii() and ch.isprintable() else "_" for ch in stem)
        stem = ascii_stem.strip("_") or "frame"
    budget = max(6, max_chars - len(prefix))
    if len(stem) <= budget:
        return prefix + stem
    # Preserve both prefix and trailing frame numbers on long filenames.
    head = max(3, (budget - 1) // 2)
    tail = max(3, budget - 1 - head)
    return f"{prefix}{stem[:head]}~{stem[-tail:]}"


def build_sheet(paths: list[Path], dst: Path, width: int) -> list[str]:
    from PIL import Image, ImageDraw

    if not 1 <= len(paths) <= 9 or dst.suffix.lower() != ".jpg":
        raise ValueError("Sheet requires 1-9 input frames and a new .jpg output path")
    cols = min(3, len(paths))
    rows = (len(paths) + cols - 1) // cols
    tile_h = width * 9 // 16
    bar_h = 34
    font, supports_unicode = _find_cjk_font()
    max_chars = max(12, (width - 16) // 18)

    page = Image.new("RGB", (width * cols, (tile_h + bar_h) * rows), (24, 24, 24))
    draw = ImageDraw.Draw(page)
    mapping: list[str] = []

    for i, img_path in enumerate(paths):
        with Image.open(img_path) as im:
            rgb = im.convert("RGB")
            rgb.thumbnail((width, tile_h))
            cell_x = (i % cols) * width
            cell_y = (i // cols) * (tile_h + bar_h)
            offset_x = cell_x + (width - rgb.width) // 2
            offset_y = cell_y + (tile_h - rgb.height) // 2
            page.paste(rgb, (offset_x, offset_y))
            label = _format_tile_label(i + 1, img_path.stem, max_chars, supports_unicode)
            draw.text((cell_x + 6, cell_y + tile_h + 5), label, font=font, fill="white")
            mapping.append(f"#{i + 1} {img_path.resolve()}")

    with dst.open("xb") as f:
        page.save(f, "JPEG", quality=88)
    return mapping


def main() -> None:
    cli = argparse.ArgumentParser(prog="context_brief.py")
    sub = cli.add_subparsers(dest="mode", required=True)

    p_find = sub.add_parser("find", help="Bounded case-insensitive multi-term search")
    p_find.add_argument("word")

    p_audit = sub.add_parser("audit", help="Streaming JSONL session audit")
    p_audit.add_argument("--results", type=Path)

    p_sheet = sub.add_parser("sheet", help="Generate labeled JPEG contact sheet")
    p_sheet.add_argument("target", type=Path)
    p_sheet.add_argument("--width", type=int, choices=(480, 640, 960), default=640)

    p_start = sub.add_parser("start", help="Dual-anchor handoff validation")
    p_start.add_argument("--source", type=Path, required=True)

    for cmd in sub.choices.values():
        cmd.add_argument("paths", type=Path, nargs="+")

    args = cli.parse_args()
    if args.mode == "find":
        lines = search_docs(args.paths, args.word)
    elif args.mode == "start":
        if len(args.paths) != 1:
            raise ValueError("Pass exactly one handoff Markdown file")
        lines = validate_handoff(args.paths[0], args.source)
    elif args.mode == "sheet":
        lines = build_sheet(args.paths, args.target, args.width)
    else:
        lines = [json.dumps(audit_sessions(args.paths, args.results), ensure_ascii=False)]

    result = "\n".join(lines)
    if len(result.encode("utf-8")) > MAX_STDOUT_BYTES:
        raise ValueError("Output exceeds 8 KiB cap; narrow your query or batch size")
    print(result)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, StopIteration, ImportError, AttributeError) as exc:
        reason_map = {
            FileNotFoundError: "File not found",
            FileExistsError: "Target already exists (refusing to overwrite)",
            PermissionError: "Permission denied",
            json.JSONDecodeError: "Invalid JSON syntax",
            UnicodeDecodeError: "File must be UTF-8 encoded",
            StopIteration: "Missing session_meta header",
        }
        if type(exc) is ValueError and str(exc):
            msg = str(exc)[:140]
        elif isinstance(exc, ImportError):
            msg = "Missing optional dependency (install Pillow for `sheet`)"
        elif type(exc) in reason_map:
            msg = reason_map[type(exc)]
        else:
            msg = f"{type(exc).__name__}: unable to read input or parse format"
        sys.exit(f"Check aborted: {msg}")
