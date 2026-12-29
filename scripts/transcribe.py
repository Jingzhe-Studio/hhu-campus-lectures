"""Local Whisper transcription. No service or network model downloads."""

import argparse
import sys
import json
import hashlib
from pathlib import Path
from media_utils import read, save, write, probe, ffmpeg, signature

EXT = {".mp4", ".m4a", ".mp3", ".wav", ".mkv", ".flac", ".webm", ".aac", ".ogg", ".mov", ".m4v"}


def stamp(ms, sub=False):
    h, r = divmod(int(ms), 3600000)
    m, r = divmod(r, 60000)
    s, ms = divmod(r, 1000)
    return f"{h:02}:{m:02}:{s:02}" + (f",{ms:03}" if sub else "")


def local_model(x):
    for p in (Path(x), Path.home() / ".cache/whisper" / (x + ".pt")):
        if p.is_file():
            return p.resolve()
    raise SystemExit("需要本地 OpenAI Whisper 模型，请用 --model 指定可信的 .pt 文件。")


def load(path, device):
    import torch, whisper

    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    print("加载", path.stem, device, flush=True)
    return whisper.load_model(str(path), device=device)


def decode(f, start, span, model, args):
    import numpy as np

    p = ffmpeg(
        "-v",
        "error",
        "-ss",
        start,
        "-i",
        f,
        "-t",
        span,
        "-map",
        "0:a:0",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-f",
        "s16le",
        "-",
    )
    if p.returncode:
        raise RuntimeError("音轨解码失败")
    samples = np.frombuffer(p.stdout, dtype="<i2").astype("float32") / 32768
    if len(samples) < max(0, span - 3) * 16000:
        raise RuntimeError("音轨比视频短，请核对原片")
    if not len(samples) or np.max(np.abs(samples)) < 0.0006:
        return []
    r = model.transcribe(
        samples,
        language=None if args.lang == "auto" else args.lang,
        task="transcribe",
        initial_prompt=args.prompt or None,
        condition_on_previous_text=False,
        fp16=str(model.device).startswith("cuda"),
        verbose=None,
        temperature=0,
        beam_size=4,
    )
    out = []
    for s in r["segments"]:
        t = s["text"].strip()
        begin = round(1000 * (start + max(0, s["start"])))
        end = round(1000 * (start + min(span, s["end"])))
        if t and begin < end:
            out.append([begin, end, t])
    return out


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


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument(
        "--from-report",
        action="store_true",
        help="Only the most recent completed download selection",
    )
    ap.add_argument("--model", default="medium")
    ap.add_argument("--lang", default="zh")
    ap.add_argument("--device", choices=["cpu", "cuda", "auto"], default="auto")
    ap.add_argument("--prompt", default="")
    ap.add_argument("--chunk", type=int, default=300)
    ap.add_argument("--audio", action="store_true", help="Also save 16 kHz mono WAV")
    args = ap.parse_args()
    source = args.input.resolve()
    root = args.out.resolve()
    files = (
        sorted(
            p
            for p in source.iterdir()
            if p.is_file() and p.suffix.lower() in EXT and ".part." not in p.name
        )
        if source.is_dir()
        else [source]
    )
    selected = []
    if args.from_report:
        report = source / "下载结果.json"
        if not source.is_dir() or not report.is_file():
            ap.error("请指定含下载结果.json 的录播目录")
        selected = sorted(read(report)["done"])
        if not all(
            isinstance(n, str)
            and not any(c in n for c in ("/", chr(92), ":"))
            and Path(n).name == n
            and n.lower().endswith(".mp4")
            for n in selected
        ):
            ap.error("课次清单异常")
        files = [source / n for n in selected]
    if not files or any(not p.is_file() for p in files):
        ap.error("未找到媒体或清单中文件缺失")
    if len({f.stem.casefold() for f in files}) != len(files):
        ap.error("存在同名不同格式文件，请分开处理")
    if args.chunk < 10:
        ap.error("分段时间至少 10 秒")
    model_path = local_model(args.model)
    options = [
        str(source),
        signature(model_path),
        args.lang,
        args.prompt,
        args.chunk,
        selected,
        4,
    ]
    state = root / ".transcript"
    settings = state / "options.json"
    if (
        root.exists()
        and any(root.iterdir())
        and (not settings.exists() or read(settings) != options)
    ):
        ap.error("请使用独立的新输出目录，或保持原有输入和转录参数以续跑")
    save(settings, options)
    model = None
    done = []
    fail = []
    load_failed = False
    for f in files:
        try:
            d, a, _ = probe(f)
            if not a:
                raise ValueError("没有音轨")
            fp = signature(f)
            cache = state / (hashlib.sha256(json.dumps(fp).encode()).hexdigest() + ".json")
            memo = read(cache) if cache.exists() else {"next": 0, "rows": []}
            if args.audio:
                wav = root / "音频" / (f.stem + ".wav")
                wav.parent.mkdir(exist_ok=True)
                if not wav.exists() or memo.get("wav") != fp:
                    tmp = wav.with_suffix(".part.wav")
                    if ffmpeg(
                        "-v",
                        "error",
                        "-y",
                        "-i",
                        f,
                        "-map",
                        "0:a:0",
                        "-ac",
                        "1",
                        "-ar",
                        "16000",
                        tmp,
                    ).returncode:
                        raise RuntimeError("提取音频失败")
                    tmp.replace(wav)
                    memo["wav"] = fp
                    save(cache, memo)
            while memo["next"] < d:
                start = memo["next"]
                end = min(d, start + args.chunk)
                if model is None:
                    load_failed = True
                    model = load(model_path, args.device)
                    load_failed = False
                print(f.name, stamp(start * 1000), stamp(end * 1000), flush=True)
                memo["rows"].extend(decode(f, start, end - start, model, args))
                memo["next"] = end
                save(cache, memo)
            if not memo["rows"]:
                raise ValueError("未识别到语音，检查静音或机位")
            export(root, f.stem, memo["rows"])
            done.append((f, memo["rows"]))
        except Exception as e:
            fail.append([f.name, str(e)[:200]])
            print("未完成", fail[-1], file=sys.stderr, flush=True)
            if load_failed:
                break
    combine(root, done)
    save(
        root / "转录结果.json",
        {
            "done": [p.name for p, r in done],
            "failed": fail,
            "pending": [p.name for p in files[len(done) + len(fail) :]],
        },
    )
    print("转录完成", len(done), "待检查", len(fail), root)
    return int(bool(fail))


if __name__ == "__main__":
    sys.exit(main())
