"""Write timestamped text, subtitles and the offline lecture reader."""

from media_utils import read, write


def stamp(ms, sub=False):
    h, r = divmod(int(ms), 3600000)
    m, r = divmod(r, 60000)
    s, ms = divmod(r, 1000)
    return f"{h:02}:{m:02}:{s:02}" + (f",{ms:03}" if sub else "")


def export(root, name, rows):
    text = [name, "自动转写，时间以本节媒体为准。", ""]
    sub = []
    for i, (a, b, t) in enumerate(rows, 1):
        text.append(f"[{stamp(a)}]  {t}")
        sub.append(f"{i}\n{stamp(a,True)} --> {stamp(b,True)}\n{t}\n")
    write(root / "分节文字稿" / (name + ".txt"), "\n".join(text) + "\n")
    write(root / "字幕" / (name + ".srt"), "\n".join(sub) + "\n")


def combine(root, done):
    import reader

    parts = [
        (root / "分节文字稿" / (f.stem + ".txt")).read_text(encoding="utf8") for f, _ in done
    ]
    write(root / "完整文字稿.txt", "\n\n".join(parts))
    title = "课堂录播"
    if done:
        meta = done[0][0].parent / ".lectures/course.json"
        if meta.exists():
            title = read(meta).get("course") or title
    reader.build(root, done, title)
