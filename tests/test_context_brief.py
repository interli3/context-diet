"""Automated offline test suite for skills/context-diet/scripts/context_brief.py."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
TOOL = REPO_ROOT / "skills" / "context-diet" / "scripts" / "context_brief.py"


def main() -> None:
    passed: list[str] = []
    with tempfile.TemporaryDirectory() as td:
        d = Path(td).resolve()

        def run(label: str, *args: str, ok: bool = True) -> str:
            proc = subprocess.run(
                [sys.executable, "-B", "-X", "utf8", str(TOOL), *args],
                capture_output=True,
                cwd=d,
                encoding="utf-8",
            )
            assert (proc.returncode == 0) == ok, (label, proc.returncode, proc.stdout, proc.stderr)
            passed.append(label)
            return proc.stdout if ok else proc.stderr

        # 1. Bounded search + case-insensitive multi-term + reject logs
        (d / "notes.md").write_text("Alpha hit line\n" * 12, encoding="utf-8")
        assert len(run("find-limit", "find", "alpha hit", "notes.md").splitlines()) == 9
        assert "no match" in run("find-miss", "find", "nonexistent_xyz", "notes.md").casefold()
        run("find-reject-jsonl", "find", "x", "session.jsonl", ok=False)

        # 2. Chinese dual-anchor start validation
        src_zh = d / "formal_zh.md"
        src_zh.write_text("生效决定：D02\n生效决定：D03\n", encoding="utf-8")
        sha_zh = hashlib.sha256(src_zh.read_bytes()).hexdigest()
        card_zh = (
            "状态：暂停\n禁令：不覆盖原件\n审核：待审\n下一步：核查缺帧\n"
            f"决定：D03\n正文指纹：{sha_zh}\n"
        )
        (d / "handoff_zh.md").write_text(card_zh, encoding="utf-8")
        out_zh = run("start-zh-pass", "start", "--source", "formal_zh.md", "handoff_zh.md")
        assert ":6 " in out_zh

        # 3. English dual-anchor start validation
        src_en = d / "formal_en.md"
        src_en.write_text("Effective-Decision: D05\n", encoding="utf-8")
        sha_en = hashlib.sha256(src_en.read_bytes()).hexdigest()
        card_en = (
            "Status: Paused\nProhibitions: Read-only\nReview: Pending\nNext: Audit\n"
            f"Decision: D05\nSource-SHA256: {sha_en}\n"
        )
        (d / "handoff_en.md").write_text(card_en, encoding="utf-8")
        assert ":6 " in run("start-en-pass", "start", "--source", "formal_en.md", "handoff_en.md")

        # 4. Multi-term case-insensitive search on Chinese/English doc
        assert ":2 " in run("find-multi-case", "find", "d03 生效", "formal_zh.md")

        # 5. Missing field, placeholder, stale decision, hash drift, >40 lines, self-source
        err_missing = run("start-missing-field", "start", "--source", "formal_zh.md", "notes.md", ok=False)
        assert "Missing or placeholder" in err_missing
        (d / "handoff_stale.md").write_text(card_zh.replace("D03", "D02"), encoding="utf-8")
        assert "Effective-Decision" in run("start-stale-decision", "start", "--source", "formal_zh.md", "handoff_stale.md", ok=False)
        src_zh.write_text("生效决定：D04\n", encoding="utf-8")
        assert "SHA-256" in run("start-hash-drift", "start", "--source", "formal_zh.md", "handoff_zh.md", ok=False)
        (d / "too_long.md").write_text("line\n" * 41, encoding="utf-8")
        run("start-too-long", "start", "--source", "formal_en.md", "too_long.md", ok=False)
        run("start-self-source", "start", "--source", "handoff_en.md", "handoff_en.md", ok=False)

        # 6. Streaming JSONL audit: dedup, resets, images, waits, fork_turns, pre-first-turn, results
        def use(i: int, c: int, o: int) -> dict:
            return {
                "type": "token_count",
                "info": {
                    "total_token_usage": {"input_tokens": i, "cached_input_tokens": c, "output_tokens": o},
                    "last_token_usage": {"input_tokens": i},
                },
            }

        def write_jsonl(name: str, events: list[dict]) -> None:
            rows = [{"type": "session_meta", "payload": {"id": name}}] + [
                {"type": "event_msg", "payload": e} for e in events
            ]
            (d / name).write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")

        call_1 = {"type": "function_call", "name": "exec", "call_id": "c1"}
        out_1 = {"type": "function_call_output", "call_id": "c1", "output": "ok"}
        write_jsonl("s1.jsonl", [use(100, 70, 1), use(100, 70, 1), call_1, out_1, use(160, 100, 5)])
        write_jsonl("s2.jsonl", [call_1, out_1, use(50, 40, 2)])
        (d / "res.json").write_text(
            json.dumps([{"id": "d1", "accepted": True}, {"id": "d1", "accepted": True}, {"id": "d2", "accepted": False}]),
            encoding="utf-8",
        )
        a = json.loads(run("audit-dedup-results", "audit", "--results", "res.json", "s1.jsonl", "s2.jsonl"))
        assert [a[k] for k in ("input", "cached", "uncached", "output", "calls_unique_id", "duplicate_calls", "initial_observed", "declared_accepted", "increments")] == [
            210, 140, 70, 7, 1, 1, [100, 50], 1, 3
        ]
        run("audit-dup-session", "audit", "s1.jsonl", "s1.jsonl", ok=False)

        write_jsonl("reset.jsonl", [use(100, 80, 4), use(5, 3, 1)])
        assert json.loads(run("audit-reset", "audit", "reset.jsonl"))["resets"] == 1

        img_ev = {"type": "message", "url": "data:image/png;base64,YWJj"}
        def tc(cid: str, name: str, opts: dict) -> dict:
            return {"type": "function_call", "name": name, "arguments": json.dumps(opts), "call_id": cid}

        write_jsonl(
            "metrics.jsonl",
            [
                img_ev,
                img_ev,
                use(120_000, 1000, 10),
                tc("w1", "wait", {"yield_time_ms": 5000}),
                tc("w2", "wait", {"yield_time_ms": 5001}),
                tc("w3", "wait", {"yield_time_ms": 1000}),
                tc("sp1", "spawn_agent", {}),
                tc("sp2", "spawn_agent", {"fork_turns": "none"}),
                {"type": "function_call_output", "output": "orphan"},
            ],
        )
        m = json.loads(run("audit-metrics", "audit", "metrics.jsonl"))
        assert [m[k] for k in (
            "images_raw", "images_unique", "image_bytes", "unique_image_bytes",
            "short_wait_le_5s", "wait_1s", "spawn_none", "spawn_omitted",
            "pre_first_turn_images", "high_start_sessions_ge_100k", "missing_output_ids",
        )] == [2, 1, 8, 4, 2, 1, 1, 1, [2], 1, 1]

        # 7. Contact sheet: widths, non-16:9 centering, CJK labels, long-prefix frame tail preservation, no overwrite
        Image.new("RGB", (540, 310), "red").save(d / "frame_a.png")
        Image.new("RGB", (300, 540), "blue").save(d / "frame_b.png")
        before = [(d / "frame_a.png").read_bytes(), (d / "frame_b.png").read_bytes()]

        run("sheet-basic-480", "sheet", "--width", "480", "out480.jpg", "frame_a.png", "frame_b.png")
        with Image.open(d / "out480.jpg") as im:
            assert im.size == (960, 270 + 34)
            # Centered red tile & centered vertical blue tile
            assert im.getpixel((240, 135))[0] > 230
            assert im.getpixel((480 + 240, 135))[2] > 230
        run("sheet-no-overwrite", "sheet", "out480.jpg", "frame_a.png", ok=False)
        assert before == [(d / "frame_a.png").read_bytes(), (d / "frame_b.png").read_bytes()]

        # CJK label differentiation & long prefix preserving trailing frame number
        for w in (640, 960):
            (d / "场景甲_0001.png").write_bytes(before[0])
            (d / "场景乙_0002.png").write_bytes(before[0])
            run(f"sheet-cjk-{w}-a", "sheet", "--width", str(w), f"cjk_{w}_a.jpg", "场景甲_0001.png")
            run(f"sheet-cjk-{w}-b", "sheet", "--width", str(w), f"cjk_{w}_b.jpg", "场景乙_0002.png")
            with Image.open(d / f"cjk_{w}_a.jpg") as ima, Image.open(d / f"cjk_{w}_b.jpg") as imb:
                assert ima.size == (w, w * 9 // 16 + 34)
                band_a = ima.crop((0, ima.height - 34, 220, ima.height)).tobytes()
                band_b = imb.crop((0, imb.height - 34, 220, imb.height)).tobytes()
                assert band_a != band_b

        (d / "very_long_common_prefix_sequence_render_0123.png").write_bytes(before[0])
        (d / "very_long_common_prefix_sequence_render_0987.png").write_bytes(before[0])
        run("sheet-long-prefix-a", "sheet", "--width", "480", "lp_a.jpg", "very_long_common_prefix_sequence_render_0123.png")
        run("sheet-long-prefix-b", "sheet", "--width", "480", "lp_b.jpg", "very_long_common_prefix_sequence_render_0987.png")
        with Image.open(d / "lp_a.jpg") as ima, Image.open(d / "lp_b.jpg") as imb:
            assert ima.crop((0, ima.height - 34, 480, ima.height)).tobytes() != imb.crop((0, imb.height - 34, 480, imb.height)).tobytes()

        print(f"ALL {len(passed)} PYTHON TESTS PASSED: {', '.join(passed)}")


if __name__ == "__main__":
    main()
