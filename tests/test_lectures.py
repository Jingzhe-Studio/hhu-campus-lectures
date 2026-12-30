"""Offline regression tests. No school session or audio model required."""

import hashlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import fetch
import lecture_export
import sense
from media_utils import save


class Selection(unittest.TestCase):
    def test_view_priority_and_missing(self):
        self.assertEqual(fetch.select_view(["教师", "学生", "课件"], "auto"), 2)
        self.assertEqual(fetch.select_view(["教师", "学生"], "auto"), 0)
        self.assertEqual(fetch.select_view(["教师", "课件"], "teacher"), 0)
        for labels, mode in [
            (["学生"], "auto"),
            (["教师"], "slides"),
            (["课件", "课件"], "auto"),
        ]:
            with self.assertRaises(ValueError):
                fetch.select_view(labels, mode)

    def test_intersection_and_exclusion(self):
        options = SimpleNamespace(
            only=["2026-01-01", "2026-01-02"], skip=["2026-01-01"], week=[1, 2], period=[3]
        )
        self.assertTrue(fetch.wanted((1, "2026-01-02", 3), options))
        for row in [
            (1, "2026-01-01", 3),
            (3, "2026-01-02", 3),
            (1, "2026-01-02", 2),
            (1, "2026-01-03", 3),
        ]:
            self.assertFalse(fetch.wanted(row, options))

    def test_unrelated_hosts_are_rejected_before_connecting(self):
        with patch.object(fetch, "MediaConnection") as connection:
            with self.assertRaises(fetch.StopDownload):
                fetch.request("https://example.org/test.mp4", 0, "")
            connection.assert_not_called()


class Response(io.BytesIO):
    status = 206

    def __init__(self, body, offset):
        super().__init__(body[offset:])
        self.headers = {
            "Content-Range": f"bytes {offset}-{len(body)-1}/{len(body)}",
            "ETag": '"sample"',
        }

    def getheader(self, key, default=None):
        return self.headers.get(key, default)


class Downloads(unittest.TestCase):
    def test_resume_and_redaction(self):
        blob = b"\0\0\0\1ftyp" + bytes(range(128))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            part = root / "sample.mp4.part"
            dest = root / "sample.mp4"
            part.write_bytes(blob[:20])
            track = part.with_suffix(".json")
            save(
                track,
                dict(
                    id=hashlib.sha256(b"/sample.mp4").hexdigest(),
                    validator='"sample"',
                    total=len(blob),
                ),
            )
            url = "https://example.org/sample.mp4?private_marker"
            res = Response(blob, 20)
            with patch.object(fetch, "request", return_value=(res, res)) as req, patch.object(
                fetch, "check_video", return_value={"audio": True}
            ), patch.object(
                fetch.shutil, "disk_usage", return_value=SimpleNamespace(free=2_000_000_000)
            ):
                fetch.transfer(url, part, dest, 12)
                req.assert_called_once_with(url, 20, '"sample"')
            self.assertEqual(dest.read_bytes(), blob)
            self.assertFalse(track.exists())
            (root / ".lectures").mkdir()
            save(
                root / ".lectures/index.json",
                {"sample.mp4": {"file": fetch.signature(dest), "audio": True, "seconds": 12}},
            )
            with patch.object(fetch, "request") as req:
                self.assertEqual(
                    fetch.process(
                        [("sample.mp4", {"src": url, "seconds": 12})], {"scan_failed": []}, root
                    ),
                    0,
                )
                req.assert_not_called()
            self.assertNotIn(
                "private_marker", (root / "下载结果.json").read_text(encoding="utf8")
            )

    def test_do_not_replace_untracked_media(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".lectures").mkdir()
            dest = root / "existing.mp4"
            dest.write_bytes(b"original")
            with patch.object(fetch, "request") as req:
                status = fetch.process(
                    [(dest.name, {"src": "unused", "seconds": 1})], {"scan_failed": []}, root
                )
                req.assert_not_called()
            self.assertEqual(status, 1)
            self.assertEqual(dest.read_bytes(), b"original")


class Exports(unittest.TestCase):
    def test_srt_and_reader(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "文字稿"
            f = root.parent / "media" / "示例 #1.mp4"
            rows = [[1234, 4567, "示例 </script><script>"], [3600000, 3602000, "结束。"]]
            lecture_export.export(root, f.stem, rows)
            lecture_export.combine(root, [(f, rows)])
            sub = (root / "字幕" / (f.stem + ".srt")).read_text(encoding="utf8")
            self.assertIn("00:00:01,234 --> 00:00:04,567", sub)
            self.assertIn("01:00:00,000", sub)
            page = (root / "检索回放.html").read_text(encoding="utf8")
            self.assertNotIn("</script><script>", page)
            self.assertIn("../media/", page)
            self.assertIn("%20%231.mp4", page)
            self.assertNotIn(str(root.parent), page)
            self.assertIn("结束。", (root / "完整文字稿.txt").read_text(encoding="utf8"))

    def test_split_preserves_chinese_and_times(self):
        text = "这是一段用于测试自动字幕分行的文字。第二句话应当紧接着第一句话。"
        result = SimpleNamespace(
            text=text, tokens=list(text), timestamps=[n / 5 for n in range(len(text))]
        )
        rows = sense.split_result(result, 5000, 15000)
        self.assertGreater(len(rows), 1)
        self.assertEqual("".join(row[2] for row in rows), text)
        self.assertEqual(rows[0][0], 5000)
        self.assertEqual(rows[-1][1], 15000)
        self.assertTrue(all(first[1] == second[0] for first, second in zip(rows, rows[1:])))


if __name__ == "__main__":
    unittest.main()
