"""Portable playback with all text embedded and media linked by relative path."""

import html
import json
import os
from pathlib import Path
from urllib.parse import quote
from media_utils import write


def build(root, done, title="课堂录播"):
    data = []
    for f, rows in done:
        try:
            url = quote(Path(os.path.relpath(f, root)).as_posix(), safe="/")
        except ValueError:
            url = f.as_uri()
        data.append([f.stem, url, rows])
    jsdata = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    page = Path(__file__).with_name("reader.html").read_text(encoding="utf-8-sig")
    write(
        root / "检索回放.html",
        page.replace("%%TITLE%%", html.escape(title)).replace("%%LECTURES%%", jsdata),
    )
