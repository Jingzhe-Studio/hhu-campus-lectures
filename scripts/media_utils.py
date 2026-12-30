from pathlib import Path
import os
import re
import json
import shutil
import subprocess

MODELS = Path.home() / ".cache/campus-lectures/models"
EXT = {".mp4", ".m4a", ".mp3", ".wav", ".mkv", ".flac", ".webm", ".aac", ".ogg", ".mov", ".m4v"}


def write(file, content):
    file.parent.mkdir(exist_ok=True, parents=True)
    tmp = file.with_name(file.name + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    tmp.replace(file)


def save(file, data):
    write(file, json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False))


def read(file):
    return json.loads(file.read_text(encoding="utf-8"))


def ffmpeg(*args):
    ff = os.getenv("LECTURE_FFMPEG") or shutil.which("ffmpeg")
    if not ff:
        import imageio_ffmpeg

        ff = imageio_ffmpeg.get_ffmpeg_exe()
    return subprocess.run(
        [str(ff), "-hide_banner", "-nostdin", *map(str, args)],
        capture_output=True,
        timeout=600,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def probe(path):
    p = ffmpeg("-i", path)
    t = p.stderr.decode(errors="replace")
    m = re.search(r"Duration: (\d+):(\d+):([.\d]+)", t)
    if not m:
        raise ValueError("读取时长失败")
    d = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])
    if d <= 0:
        raise ValueError("空文件")
    return d, "Audio: " in t, "Video: " in t


def check_video(file, expected):
    d, a, v = probe(file)
    if not v or (expected and abs(d - expected) > 12):
        raise ValueError("无视频或时长不匹配")
    for pos in (min(8, d / 10), max(0, d - 12)):
        p = ffmpeg(
            "-v",
            "error",
            "-ss",
            pos,
            "-i",
            file,
            "-map",
            "0:v:0",
            "-frames:v",
            "1",
            "-vf",
            "scale=128:-2",
            "-f",
            "rawvideo",
            "-",
        )
        if p.returncode or not p.stdout:
            raise ValueError("视频解码失败")
    return {"seconds": d, "audio": a, "bytes": file.stat().st_size}


def signature(path):
    s = path.stat()
    return [str(path.resolve()), s.st_size, s.st_mtime_ns]
