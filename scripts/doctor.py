"""Check the selected environment without opening a course or contacting the network."""

import argparse
import sys
from media_utils import ffmpeg, MODELS


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode", choices=["all", "local", "download"], default="all")
    ap.add_argument("--no-models", action="store_true")
    args = ap.parse_args()
    print("Python", sys.version.split()[0], sys.executable)
    p = ffmpeg("-version")
    if p.returncode:
        raise SystemExit("FFmpeg 自检失败")
    print(p.stdout.decode(errors="replace").splitlines()[0][:85])
    if args.mode != "local":
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            try:
                browser = pw.chromium.launch(
                    channel="msedge", headless=True, chromium_sandbox=True
                )
            except Exception as e:
                raise SystemExit("Edge 启动失败，请检查是否已安装桌面版 Microsoft Edge。") from e
            print("Edge", browser.version)
            browser.close()
    if args.mode != "download":
        import numpy, sherpa_onnx

        print("NumPy", numpy.__version__, "sherpa-onnx", sherpa_onnx.__version__)
        if not args.no_models:
            import sense

            sense.init(
                [MODELS / "model.int8.onnx", MODELS / "tokens.txt", MODELS / "silero_vad.onnx"]
            )
            sherpa_onnx.VoiceActivityDetector(sense.config, buffer_size_in_seconds=50)
            print("SenseVoiceSmall 和 Silero VAD 加载成功", MODELS)


if __name__ == "__main__":
    main()
