"""SenseVoiceSmall / Silero VAD for hhu-campus-lectures, local ONNX files only."""

import os
import sys
import argparse
import json
import hashlib
import time
import re
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed
from media_utils import EXT, MODELS, probe, read, save, signature, ffmpeg
from lecture_export import combine, export

os.environ["OMP_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"


def init(paths):
    global rec, config, so, np
    import sherpa_onnx as so
    import numpy as np

    rec = so.OfflineRecognizer.from_sense_voice(
        model=str(paths[0]), tokens=str(paths[1]), language="zh", use_itn=True, num_threads=1
    )
    config = so.VadModelConfig()
    config.silero_vad.model = str(paths[2])
    config.silero_vad.threshold = 0.38
    config.silero_vad.min_silence_duration = 0.52
    config.silero_vad.min_speech_duration = 0.2
    config.silero_vad.max_speech_duration = 22
    config.num_threads = 1


def split_result(r, lo, hi):
    text = r.text.strip()
    if not text:
        return []
    toks = r.tokens
    ts = r.timestamps
    if not ts or len(ts) != len(toks) or len(text) < 28:
        return [[lo, hi, text]]
    out = []
    a = lo
    line = ""
    for i, t in enumerate(toks):
        line += t.replace("▁", " ")
        if i + 1 < len(ts) and (
            len(line) >= 34 or (len(line) >= 16 and t in "，。；？！、：,.?!")
        ):
            if t.isascii() and t.isalnum() and toks[i + 1].isascii() and toks[i + 1].isalnum():
                continue
            end = min(hi, lo + round(ts[i + 1] * 1000))
            if end - a >= 800 and hi - end >= 650:
                out.append([a, end, line.strip()])
                a = end
                line = ""
    if line.strip():
        out.append([a, hi, line.strip()])
    if re.sub(r"\s", "", "".join(x[2] for x in out)) != re.sub(r"\s", "", text):
        return [[lo, hi, text]]
    return out


def run_one(path, root):
    f = Path(path)
    dur, audio, _ = probe(f)
    if not audio:
        raise ValueError("无音轨")
    cache = (
        root
        / ".sense"
        / ("seg-" + hashlib.sha256(json.dumps(signature(f)).encode()).hexdigest() + ".json")
    )
    m = read(cache) if cache.exists() else {"next": 0, "rows": []}
    while m["next"] < dur:
        start = m["next"]
        end = min(dur, start + 300)
        p = ffmpeg(
            "-v",
            "error",
            "-threads",
            "1",
            "-ss",
            start,
            "-i",
            f,
            "-t",
            end - start,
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
            raise RuntimeError("解码失败")
        data = np.frombuffer(p.stdout, dtype="<i2").astype("float32") / 32768
        if len(data) < (end - start - 4) * 16000:
            raise RuntimeError("音轨时长异常")
        vad = so.VoiceActivityDetector(config, buffer_size_in_seconds=50)
        segs = []
        for j in range(0, len(data) + 512, 512):
            if j >= len(data):
                vad.flush()
            else:
                vad.accept_waveform(data[j : j + 512])
            while not vad.empty():
                v = vad.front
                left = max(0, v.start)
                right = min(len(data), v.start + len(v.samples))
                if segs and right - segs[-1][0] < 340000 and left - segs[-1][1] < 20480:
                    segs[-1] = (segs[-1][0], right)
                elif right > left:
                    segs.append((left, right))
                vad.pop()
        for i, (lo, hi) in enumerate(segs):
            lo = max(0, lo - 1800, ((segs[i - 1][1] + lo) // 2 if i else 0))
            hi = min(
                len(data),
                hi + 2600,
                ((segs[i + 1][0] + hi) // 2 if i + 1 < len(segs) else len(data)),
            )
            if hi <= lo:
                continue
            s = rec.create_stream()
            s.accept_waveform(16000, data[lo:hi])
            rec.decode_stream(s)
            rows = split_result(
                s.result, round(start * 1000 + lo / 16), round(start * 1000 + hi / 16)
            )
            for a, b, t in rows:
                a = max(a, m["rows"][-1][1] if m["rows"] else 0)
                b = min(b, round(end * 1000))
                if a < b and any(ch.isalnum() for ch in t):
                    m["rows"].append([a, b, t])
        m["next"] = end
        save(cache, m)
    if not m["rows"]:
        raise ValueError("未识别到语音")
    export(root, f.stem, m["rows"])
    return m["rows"]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--from-report", action="store_true")
    p.add_argument("--jobs", type=int, default=4)
    p.add_argument("--model", type=Path, default=MODELS / "model.int8.onnx")
    p.add_argument("--tokens", type=Path, default=MODELS / "tokens.txt")
    p.add_argument("--vad", type=Path, default=MODELS / "silero_vad.onnx")
    a = p.parse_args()
    src = a.input.resolve()
    root = a.out.resolve()
    if a.jobs < 1:
        p.error("--jobs 至少为 1")
    if not src.exists():
        p.error("输入路径不存在")
    files = (
        [src]
        if src.is_file()
        else sorted(
            f
            for f in src.iterdir()
            if f.is_file() and f.suffix.lower() in EXT and ".part." not in f.name
        )
    )
    if a.from_report:
        if not (src / "下载结果.json").is_file():
            p.error("请指定含下载结果.json 的录播目录")
        names = read(src / "下载结果.json")["done"]
        if any(
            not isinstance(n, str)
            or any(c in n for c in ("/", chr(92), ":"))
            or Path(n).name != n
            or not n.lower().endswith(".mp4")
            for n in names
        ):
            p.error("清单异常")
        files = sorted(src / n for n in names)
    if (
        not files
        or any(not f.is_file() for f in files)
        or len({f.stem.casefold() for f in files}) != len(files)
    ):
        p.error("无媒体、缺文件或同名冲突")
    paths = [a.model, a.tokens, a.vad]
    if not all(x.is_file() for x in paths):
        p.error(
            "缺少模型。请先执行 python install.py --mode local 或指定 --model、--tokens 和 --vad"
        )
    opt = {
        "input": str(src),
        "models": [signature(x) for x in paths],
        "files": [f.name for f in files],
    }
    settings = root / ".sense/settings.json"
    if root.exists() and any(root.iterdir()) and (not settings.exists() or read(settings) != opt):
        p.error("请使用新输出目录或相同参数恢复")
    save(settings, opt)
    done = {}
    bad = []
    t = time.time()
    with ProcessPoolExecutor(
        max_workers=min(len(files), a.jobs), initializer=init, initargs=(paths,)
    ) as pool:
        jobs = {pool.submit(run_one, f, root): f for f in reversed(files)}
        for job in as_completed(jobs):
            f = jobs[job]
            try:
                done[f] = job.result()
                print(
                    "完成", f.name, len(done[f]), "累计耗时", round(time.time() - t), flush=True
                )
            except Exception as e:
                bad.append([f.name, str(e)[:150]])
                print("失败", bad[-1], flush=True)
            save(
                root / "转录结果.json",
                dict(
                    done=[k.name for k in sorted(done)],
                    failed=bad,
                    pending=[
                        k.name
                        for k in files
                        if k not in done and k.name not in [v[0] for v in bad]
                    ],
                ),
            )
    combine(root, sorted(done.items()))
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
