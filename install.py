"""Build an isolated environment. Only the installer fetches public model files."""

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from urllib.request import urlopen
import zipfile

ROOT = Path(__file__).resolve().parent
CACHE = Path.home() / ".cache" / "campus-lectures" / "models"
MODEL = "sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17"
ORIGINS = {
    "hf": f"https://huggingface.co/csukuangfj/{MODEL}/resolve/main/",
    "cn": f"https://modelscope.cn/models/WEAAEW/{MODEL}/resolve/master/",
}
CHECKSUM = {
    "model.int8.onnx": "c71f0ce00bec95b07744e116345e33d8cbbe08cef896382cf907bf4b51a2cd51",
    "tokens.txt": "f449eb28dc567533d7fa59be34e2abca8784f771850c78a47fb731a31429a1dc",
    "silero_vad.onnx": "f6f4407b41e05e277e7f5cfd9b9ae957b1dfe763c6076a934734c0b448e09b31",
}


def digest(path):
    sha = hashlib.sha256()
    with path.open("rb") as f:
        for buf in iter(lambda: f.read(1024 * 1024), b""):
            sha.update(buf)
    return sha.hexdigest()


def fetch_models(pip, origin):
    CACHE.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=CACHE) as tmp:
        for name, expected in CHECKSUM.items():
            target = CACHE / name
            if target.is_file() and digest(target) == expected:
                print("已验证", name)
                continue
            print("准备模型文件", name, flush=True)
            stage = Path(tmp) / name
            if name == "silero_vad.onnx":
                # Take only the ONNX data from the wheel. No PyTorch needed.
                subprocess.run(
                    [
                        *pip,
                        "download",
                        "--no-deps",
                        "--only-binary=:all:",
                        "--dest",
                        tmp,
                        "silero-vad==6.3",
                    ],
                    check=True,
                )
                with zipfile.ZipFile(next(Path(tmp).glob("silero_vad-*.whl"))) as z:
                    stage.write_bytes(z.read("silero_vad/data/silero_vad.onnx"))
            else:
                with urlopen(ORIGINS[origin] + name, timeout=60) as src, stage.open("wb") as dst:
                    shutil.copyfileobj(src, dst)
            if digest(stage) != expected:
                raise ValueError(f"{name} 校验失败，未安装")
            stage.replace(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mode",
        choices=["all", "download", "local"],
        default="all",
        help="all: 下载和中文转写，download: 仅录播下载，local: 仅中文转写",
    )
    parser.add_argument(
        "--source", choices=ORIGINS, default="hf", help="SenseVoice 模型来源，cn 为 ModelScope"
    )
    parser.add_argument("--no-models", action="store_true", help="仅安装依赖，手动指定模型")
    args = parser.parse_args()
    if sys.version_info < (3, 10):
        parser.error("请使用 Python 3.10 或以上版本，建议 3.12")
    venv = ROOT / ".venv"
    py = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not py.is_file():
        subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
    pip = [str(py), "-m", "pip", "--disable-pip-version-check"]
    deps = (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
    deps = [x for x in deps if x and not x.startswith("#")]
    if args.mode == "download":
        deps = [x for x in deps if x.startswith(("playwright", "imageio-ffmpeg"))]
    if args.mode == "local":
        deps = [x for x in deps if not x.startswith("playwright")]
    subprocess.run([*pip, "install", "--only-binary=:all:", *deps], check=True)
    if args.mode != "download" and not args.no_models:
        fetch_models(pip, args.source)
    subprocess.run(
        [str(py), str(ROOT / "scripts" / "doctor.py"), "--mode", args.mode]
        + (["--no-models"] if args.no_models else []),
        check=True,
    )
    print("安装完成。请用此解释器运行技能脚本", py)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        sys.exit(f"安装未完成，检查网络和 Python 版本后可重试。{exc}")
