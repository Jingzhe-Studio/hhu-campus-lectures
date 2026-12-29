"""HHU teaching center, user login in ephemeral Edge. No cookie or playback URL export."""

import sys
import time
import re
import math
import argparse
import shutil
import ssl
import hashlib
import http.client
from datetime import date
from urllib.parse import urlsplit
from pathlib import Path
from media_utils import check_video, read, save, signature

SITE = "https://zhjs161.hhu.edu.cn/TeachingCenterStudentWeb/index.html"
LIST = SITE + "#/teacherVideoResource.htm"
label = re.compile(r"【第\s*(\d+)周】\s*(20\d\d-\d\d-\d\d)\s*星期.\s*第(\d+)节次")
media = re.compile(
    r"^https://zhjs\d+\.hhu\.edu\.cn(?::(?:9090|443))?/+[\w./-]+\.mp4(?:\?[^#\s]+)?$", re.I
)


def fields(p):
    return p.locator(".el-select input:visible").evaluate_all("els => els.map(e=>e.value)")


def choose(p, idx, txt):
    if fields(p)[idx] == txt:
        return False
    p.locator(".el-select input:visible").nth(idx).click(timeout=5000)
    items = p.locator(".el-select-dropdown__item:visible")
    items.first.wait_for(timeout=5000)
    item = items.filter(has_text=re.compile(r"^\s*" + re.escape(txt) + r"\s*$"))
    if item.count() != 1:
        p.keyboard.press("Escape")
        raise RuntimeError("课程或学期未唯一匹配，请核对全称和班级")
    item.first.click(timeout=4000)
    p.wait_for_timeout(1200)
    return True


def current(p):
    if not p.url.startswith(LIST) or fields(p)[:3] != [term, course, "全部周次"]:
        raise ValueError("列表课程或学期不匹配")
    t = p.locator("body").inner_text()
    rows = [(int(m[1]), m[2], int(m[3])) for m in label.finditer(t)]
    total = re.search(r"共\s*(\d+)\s*条", t)
    return rows, int(total[1]) if total else None


def settle(p):
    # The selector can change before the previous course cards disappear.
    p.wait_for_timeout(550)
    try:
        p.wait_for_load_state("networkidle", timeout=15000)
    except Exception:
        pass
    p.locator(".el-loading-mask:visible").first.wait_for(state="hidden", timeout=45000)


def select_course(p):
    p.locator(".el-select input:visible").nth(2).wait_for(timeout=20000)
    settle(p)
    for i, name in enumerate((term, course, "全部周次")):
        if choose(p, i, name):
            settle(p)
    p.get_by_text(label).first.wait_for(timeout=30000)
    rows, total = current(p)
    for _ in range(25):
        p.wait_for_timeout(700)
        again, count = current(p)
        if (again, count) == (rows, total) and count and rows:
            break
        rows, total = again, count
    else:
        raise ValueError("选课后列表未稳定")
    print("列表共", total, "条", flush=True)
    return rows, total


def open_one(ctx, p, row):
    current(p)
    w, d, n = row
    date_filter = re.compile(
        r"【第\s*0*" + str(w) + r"周】\s*" + d + r"\s*星期.\s*第0*" + str(n) + r"节次"
    )
    el = p.get_by_text(date_filter).filter(visible=True)
    if el.count() != 1:
        raise ValueError("该课次匹配到 " + str(el.count()) + " 条")
    with ctx.expect_page(timeout=10000) as ev:
        el.first.click(timeout=5000)
    q = ev.value
    try:
        q.wait_for_url(
            SITE + "#/fullpage/videoDetail.htm**", wait_until="domcontentloaded", timeout=30000
        )
        q.get_by_text(course, exact=False).first.wait_for(timeout=18000)
        q.locator("video").first.wait_for(state="attached", timeout=15000)
        q.wait_for_timeout(300)
        return q
    except Exception:
        q.close()
        raise


def select_view(labels, mode):
    if mode == "teacher":
        want = "教师"
    elif mode == "auto" and "课件" not in labels:
        want = "教师"
    else:
        want = "课件"
    if labels.count(want) != 1:
        raise ValueError("所需机位不存在或重复")
    return labels.index(want)


def collect(ctx, p, row, mode):
    w, d, n = row
    q = open_one(ctx, p, row)
    records = []
    try:
        body = q.locator("body").inner_text()
        tm = re.search(
            r"时间[\s：:]*(20\d\d-\d\d-\d\d)\s+(\d\d:\d\d)\s*[-至~—]\s*(\d\d:\d\d)", body
        )
        if not tm or tm[1] != d or course not in body:
            raise ValueError("课程或时间不匹配")
        segments = list(dict.fromkeys(re.findall(r"第\s*\d+\s*段", body))) or ["第1段"]
        last = set()
        for j, seg in enumerate(segments):
            if j or len(segments) > 1:
                q.get_by_text(seg, exact=True).first.click(timeout=5000)
                q.wait_for_timeout(900)
            for retry in range(48):
                labels = [
                    {"老师": "教师"}.get(s.strip(), s.strip())
                    for s in q.locator(".el-checkbox__label").all_text_contents()
                    if s.strip() in ("老师", "教师", "学生", "课件")
                ]
                vs = q.locator("video").evaluate_all(
                    "vs=>vs.map(v=>({src:v.currentSrc||v.src||'',seconds:Number.isFinite(v.duration)?v.duration:0}))"
                )
                if labels and len(labels) == len(vs) and (retry >= 8 or "课件" in labels):
                    try:
                        idx = select_view(labels, mode)
                    except ValueError:
                        pass
                    else:
                        v = vs[idx]
                        if (
                            v["src"] not in last
                            and media.fullmatch(v["src"])
                            and (v["seconds"] or retry >= 8)
                        ):
                            break
                q.wait_for_timeout(250)
            else:
                raise ValueError("未找到指定机位或有效的分段 MP4")
            last.update(a["src"] for a in vs)
            stem = f"第{w:02d}周_{d}_{tm[2].replace(':','')}_第{n:02d}节"
            if len(segments) > 1:
                stem += f"_第{j+1:02d}段"
            records.append((stem + "_" + labels[idx] + ".mp4", v))
    finally:
        q.close()
    return records


def wanted(row, a):
    w, d, n = row
    return (
        d not in a.skip
        and (not a.only or d in a.only)
        and (not a.week or w in a.week)
        and (not a.period or n in a.period)
    )


def scan(ctx, p, a):
    rows, total = select_course(p)
    if not total:
        raise ValueError("没有课程总数")
    size = int(re.search(r"\d+", fields(p)[3])[0]) if len(fields(p)) > 3 else len(rows)
    if len(rows) != min(size, total):
        raise ValueError("首屏仍在加载")
    seen = set()
    batch = []
    bad = []
    skipped = []
    for num in range(1, math.ceil(total / size) + 1):
        if str(num) not in p.locator(".el-pager li.active").all_inner_texts() and total > size:
            previous = rows
            p.locator(".el-pager li").filter(
                has_text=re.compile("^" + str(num) + "$")
            ).first.click(timeout=6000)
            for _ in range(65):
                p.wait_for_timeout(250)
                rows, now = current(p)
                if (
                    rows
                    and rows != previous
                    and now == total
                    and str(num) in p.locator(".el-pager li.active").all_inner_texts()
                ):
                    break
            else:
                raise ValueError("翻页超时")
        if len(rows) != min(size, total - (num - 1) * size):
            raise ValueError("该页条数不符")
        for row in rows:
            if row in seen:
                raise ValueError("重复课次")
            seen.add(row)
            if not wanted(row, a):
                skipped.append(row)
                continue
            if a.list_only:
                print("课次", *row)
                continue
            for attempt in range(2):
                try:
                    records = collect(ctx, p, row, a.view)
                    batch.extend(records)
                    print("已核对", *[f for f, v in records], flush=True)
                    break
                except Exception as e:
                    if attempt:
                        bad.append(row)
                        print(
                            "无法读取",
                            row,
                            (
                                str(e)[:95]
                                if isinstance(e, ValueError) and "http" not in str(e)
                                else type(e).__name__
                            ),
                            flush=True,
                        )
                    else:
                        p.wait_for_timeout(700)
            if len(bad) >= 3 and not batch:
                raise ValueError("开头三节均无法读取，请核对权限或页面布局")
    if len(seen) != total:
        raise ValueError("列表计数有误")
    return batch, {
        "total": total,
        "selected": sorted(seen - set(skipped)),
        "excluded": skipped,
        "scan_failed": bad,
    }


class StopDownload(Exception):
    pass


campus_route = None


class MediaConnection(http.client.HTTPSConnection):
    def connect(self):
        if not campus_route:
            return super().connect()
        import campus, socket

        ip = campus.resolve(self.host, *campus_route)
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as raw:
            raw.settimeout(self.timeout)
            raw.setsockopt(socket.IPPROTO_IP, 31, campus_route[0].to_bytes(4, "big"))
            raw.connect((ip, self.port))
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)


def request(url, start, validator):
    if not media.fullmatch(url) or ".." in urlsplit(url).path:
        raise StopDownload("非平台 MP4")
    u = urlsplit(url)
    headers = {
        "Referer": "https://zhjs161.hhu.edu.cn/",
        "Accept-Encoding": "identity",
        "Range": f"bytes={start}-",
        "Connection": "close",
    }
    if start and validator:
        headers["If-Range"] = validator
    conn = MediaConnection(
        u.hostname, u.port or 443, timeout=45, context=ssl.create_default_context()
    )
    try:
        conn.request("GET", u.path + ("?" + u.query if u.query else ""), headers=headers)
        return conn, conn.getresponse()
    except Exception:
        conn.close()
        raise


def transfer(url, part, dest, duration):
    track = part.with_suffix(".json")
    identity = hashlib.sha256(urlsplit(url).path.encode()).hexdigest()
    for trial in range(3):
        state = read(track) if track.exists() else {}
        pos = (
            part.stat().st_size
            if part.exists() and state.get("id") == identity and state.get("validator")
            else 0
        )
        if pos >= state.get("total", 0):
            pos = 0
        try:
            conn, res = request(url, pos, state.get("validator"))
            try:
                if res.status in (401, 403, 404, 429):
                    raise StopDownload("登录、权限、链接或频率限制 HTTP " + str(res.status))
                if res.status == 206:
                    cr = re.fullmatch(
                        r"bytes (\d+)-(\d+)/(\d+)", res.getheader("Content-Range", "")
                    )
                    if not cr or int(cr[1]) != pos or int(cr[2]) + 1 != int(cr[3]):
                        raise StopDownload("分段范围异常")
                    total = int(cr[3])
                elif res.status == 200:
                    pos = 0
                    total = int(res.getheader("Content-Length", "0"))
                else:
                    raise OSError("HTTP " + str(res.status))
                etag = res.getheader("ETag", "")
                marker = (
                    etag
                    if etag and not etag.startswith("W/")
                    else res.getheader("Last-Modified", "")
                )
                if pos and (state["total"] != total or marker != state["validator"]):
                    save(track, {})
                    raise OSError("原文件变化，重新下载")
                if total < 1 or shutil.disk_usage(part.parent).free < total - pos + 1_000_000_000:
                    raise StopDownload("文件大小异常或磁盘不足")
                with part.open("ab" if pos else "wb") as f:
                    save(track, dict(id=identity, total=total, validator=marker))
                    while pos < total:
                        chunk = res.read(min(512 * 1024, total - pos))
                        if not chunk:
                            raise OSError("下载中断")
                        if not pos and b"ftyp" not in chunk[:128]:
                            raise StopDownload("响应并非 MP4，请重新登录")
                        f.write(chunk)
                        pos += len(chunk)
            finally:
                res.close()
                conn.close()
            meta = check_video(part, duration)
            if dest.exists():
                raise StopDownload("已有同名文件")
            part.rename(dest)
            track.unlink(missing_ok=True)
            return meta
        except (OSError, http.client.HTTPException):
            if trial == 2:
                raise
            time.sleep(2**trial)


def process(batch, info, root):
    state = root / ".lectures"
    index = state / "index.json"
    known = read(index) if index.exists() else {}
    info.update(done=[], failed=[], no_audio=[])
    fatal = 0
    for name, v in batch:
        dest = root / name
        try:
            if dest.exists():
                meta = known.get(name, {})
                if meta.get("file") != signature(dest):
                    raise StopDownload("已有未登记或已更改的同名文件，保留原件")
                if v["seconds"] and abs(meta["seconds"] - v["seconds"]) > 12:
                    raise StopDownload("已有文件时长不同")
                print("复用", name)
            else:
                print("下载", name, flush=True)
                meta = transfer(v["src"], state / (name + ".part"), dest, v["seconds"])
                meta["file"] = signature(dest)
                known[name] = meta
                save(index, known)
            if not meta["audio"]:
                info["no_audio"].append(name)
            info["done"].append(name)
            fatal = 0
        except Exception as e:
            reason = str(e) if isinstance(e, (ValueError, StopDownload)) else type(e).__name__
            info["failed"].append([name, reason])
            print("未完成", name, reason, flush=True)
            fatal += 1
            if (
                fatal >= 3
                or "HTTP 429" in reason
                or "HTTP 403" in reason
                or "HTTP 401" in reason
                or "磁盘不足" in reason
            ):
                break
        finally:
            save(root / "下载结果.json", info)
    info["pending"] = [
        n for n, v in batch if n not in info["done"] and n not in [i[0] for i in info["failed"]]
    ]
    save(root / "下载结果.json", info)
    print(
        "完成",
        len(info["done"]),
        "失败",
        len(info["failed"]),
        "未尝试",
        len(info["pending"]),
        "无音轨",
        len(info["no_audio"]),
    )
    return int(any(info[k] for k in ["failed", "scan_failed", "pending", "no_audio"]))


def main():
    global course, term, campus_route
    ap = argparse.ArgumentParser(description=__doc__)
    for x in ("course", "term"):
        ap.add_argument("--" + x, required=True)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--view", choices=["auto", "slides", "teacher"], default="auto")
    for x in ("skip", "only"):
        ap.add_argument(
            "--" + x,
            action="append",
            default=[],
            type=lambda x: date.fromisoformat(x).isoformat(),
        )
    for x in ("week", "period"):
        ap.add_argument("--" + x, action="append", default=[], type=int)
    ap.add_argument("--list-only", action="store_true")
    ap.add_argument("--login-timeout", type=int, default=420)
    ap.add_argument("--campus-index", type=int)
    ap.add_argument("--dns", help="IPv4 DNS on the selected campus interface")
    a = ap.parse_args()
    course = a.course
    term = a.term
    extra = []
    if a.campus_index or a.dns:
        if not (a.campus_index and a.dns and sys.platform == "win32"):
            ap.error("Windows 校园网专用，需同时提供 --campus-index 和 --dns")
        import campus

        campus_route = (a.campus_index, a.dns)
        extra.append(campus.rules(*campus_route))
    root = a.out.resolve()
    settings = root / ".lectures/course.json"
    config = dict(course=course, term=term)
    if (
        root.exists()
        and any(root.iterdir())
        and (not settings.exists() or read(settings) != config)
    ):
        ap.error("请用空目录或该课程先前创建的目录，避免混入其他课程")
    save(settings, config)
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            channel="msedge",
            headless=False,
            chromium_sandbox=True,
            args=["--mute-audio", "--no-first-run", "--no-proxy-server", *extra],
        )
        try:
            ctx = browser.new_context(
                viewport={"width": 1480, "height": 900}, locale="zh-CN", accept_downloads=False
            )
            page = ctx.new_page()
            print("请在新开的 Edge 自行登录，进入录播列表。无需回车。", flush=True)
            page.goto(LIST, wait_until="domcontentloaded", timeout=45000)
            deadline = time.monotonic() + a.login_timeout
            while time.monotonic() < deadline:
                page = next(
                    (
                        q
                        for q in reversed(ctx.pages)
                        if q.url.startswith(LIST) and len(fields(q)) >= 3
                    ),
                    None,
                )
                if page:
                    break
                if not ctx.pages:
                    raise ValueError("登录窗口已关闭")
                ctx.pages[-1].wait_for_timeout(900)
            else:
                raise ValueError("登录等待超时")
            batch, info = scan(ctx, page, a)
        finally:
            browser.close()
    save(root / "课次.json", info)
    if not info["selected"]:
        raise ValueError("未匹配到任何课次")
    if a.list_only:
        return 0
    if len({n for n, v in batch}) != len(batch):
        raise ValueError("重复的分段名，已停止")
    return process(batch, info, root)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        print(
            "已停止",
            (
                str(e)
                if isinstance(e, (ValueError, RuntimeError)) and "http" not in str(e).lower()
                else type(e).__name__
            ),
            file=sys.stderr,
        )
        sys.exit(1)
