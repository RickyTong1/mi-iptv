#!/usr/bin/env python3
"""
build_playlist.py — 从 iptv-org 全量流生成小米电视可用的 M3U 播放列表

L3 文档：
  utility: 拉取 iptv-org 结构化 JSON（channels/streams/logos），过滤停播频道，
           合并手工额外源（extra_streams.toml），按 category 分组，输出 playlist.m3u。
  input:   iptv-org API (channels.json / streams.json / logos.json) + extra_streams.toml
  output:  playlist.m3u（全量大 M3U，含 tvg-logo/group-title/user-agent）, dead.log（验证失败清单）
  关联:    extra_streams.toml（手工源）, deploy/deploy.sh（一键部署调用本脚本）

零第三方依赖（Python 3.11+ 标准库：tomllib/urllib/json/concurrent.futures）。

用法：
  python3 build_playlist.py                # 默认不验证，秒级生成全量
  python3 build_playlist.py --validate     # 并发验证清理死链（约10-20分钟）
  python3 build_playlist.py --workers 80   # 调并发
  python3 build_playlist.py --category news
  python3 build_playlist.py --no-cache     # 强制重下 JSON

EPG 节目单（可选）：设环境变量 MI_IPTV_EPG_URL 指向一个 XMLTV URL，
  脚本会写入 #EXTM3U 头的 url-epg，播放器自动加载。
"""

import argparse
import json
import os
import re
import sys
import time
import tomllib
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import urllib.request

# ============ 常量 ============
API_BASE = "https://iptv-org.github.io/api"
CACHE_DIR = Path.home() / ".cache" / "mi-iptv"
CACHE_TTL = 86400  # 24h
DEFAULT_WORKERS = 50
HTTP_TIMEOUT = 5  # 验证时单流超时

# EPG 节目单 URL（可配置，默认空）。设环境变量 MI_IPTV_EPG_URL 启用。
EPG_URL = os.environ.get("MI_IPTV_EPG_URL", "").strip()

# 「★推荐」置顶分组：开机进播放器第一个分组就是它，放权威台方便快速选台。
# (channel_id, feed)：feed=None 匹配该频道所有 feed；feed="English" 只匹配英语 feed。
# channel_id 对应 iptv-org channels.json 的 id。改这个列表即可调整推荐台。
RECOMMENDED = [
    ("BBCNews.uk", None),
    ("AlJazeera.qa", "English"),
    ("France24.fr", "English"),
    ("DW.de", "English"),
    ("CGTN.cn", None),
    ("NHKWorldJapan.jp", None),
    ("TRTWorld.tr", None),
    ("WION.in", None),
    ("i24NEWSEnglishWorld.il", None),
    ("ArirangTV.kr", None),
    ("SkyNews.uk", None),
    ("SkyNews.ie", None),
    ("ABCNewsLive1.us", None),
    ("CBSNews247.us", None),
    ("ScrippsNews.us", None),
    ("BloombergTV.us", "US"),
    ("ReutersTV.us", None),
]

# 画质排序权重（越高越优）
QUALITY_RANK = {
    "1080p": 100, "1080i": 100, "720p": 80, "576p": 60,
    "480p": 40, "sd": 30, "360p": 20,
}
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"

# 裸 IP 明文 http 直链识别（透明度统计用）
RAW_IP_RE = re.compile(r"^http://\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}")


# ============ 网络与缓存 ============
def fetch(url, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    return urllib.request.urlopen(req, timeout=timeout).read()


def load_json_cached(name, url, no_cache=False):
    """带 24h 缓存的 JSON 下载，避免重复拉几十 MB。"""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    f = CACHE_DIR / name
    if not no_cache and f.exists() and (time.time() - f.stat().st_mtime) < CACHE_TTL:
        print(f"  缓存命中: {name}")
        return json.loads(f.read_text("utf-8"))
    print(f"  下载: {url}")
    data = fetch(url)
    f.write_bytes(data)
    return json.loads(data.decode("utf-8", "ignore"))


# ============ 流处理 ============
def quality_score(q):
    if not q:
        return 0
    q = q.lower()
    for k, v in QUALITY_RANK.items():
        if k in q:
            return v
    return 0


def check_stream(stream, timeout=HTTP_TIMEOUT):
    """HTTP GET 检测流是否可访问。200/206 视为可用。"""
    url = stream["url"]
    headers = {"User-Agent": stream.get("user_agent") or UA}
    if stream.get("referrer"):
        headers["Referer"] = stream["referrer"]
    try:
        req = urllib.request.Request(url, headers=headers, method="GET")
        resp = urllib.request.urlopen(req, timeout=timeout)
        return resp.status in (200, 206)
    except Exception:
        return False


# ============ 主流程 ============
def main():
    ap = argparse.ArgumentParser(description="生成小米电视 IPTV 播放列表")
    ap.add_argument("--validate", action="store_true", help="并发验证清理死链")
    ap.add_argument("--workers", type=int, default=DEFAULT_WORKERS, help="并发数")
    ap.add_argument("--category", help="只生成某分类（如 news/sports/movies）")
    ap.add_argument("--no-cache", action="store_true", help="强制重新下载 JSON")
    args = ap.parse_args()

    project_dir = Path(__file__).resolve().parent

    # 1. 读手工源
    extra = []
    extra_file = project_dir / "extra_streams.toml"
    if extra_file.exists():
        with open(extra_file, "rb") as f:
            extra = tomllib.load(f).get("stream", [])
        print(f"手工源: {len(extra)} 条")

    # 2. 拉取 iptv-org 数据
    print("拉取 iptv-org 数据...")
    channels = load_json_cached("channels.json", f"{API_BASE}/channels.json", args.no_cache)
    streams = load_json_cached("streams.json", f"{API_BASE}/streams.json", args.no_cache)
    logos = load_json_cached("logos.json", f"{API_BASE}/logos.json", args.no_cache)

    # 3. 过滤停播频道（closed != null）。不过滤 NSFW（用户要求保留，上游有流即收）
    live = {c["id"]: c for c in channels if not c.get("closed")}
    print(f"存活频道: {len(live)}（剔除停播 {len(channels) - len(live)}）")

    # logo 索引：channel -> url（取首条）
    logo_map = {}
    for l in logos:
        cid = l.get("channel")
        if cid and cid not in logo_map and l.get("url"):
            logo_map[cid] = l["url"]

    # 4. 流分组与选流
    #    策略：按 (channel, feed) 分组，同组取 quality 最高；不同 feed 都保留（地区差异）
    #    channel=null 的流保留，放"未分类"组（用户要尽可能多）
    grouped = defaultdict(list)
    orphans = []
    for s in streams:
        cid = s.get("channel")
        if not cid:
            orphans.append(s)
            continue
        if cid not in live:
            continue
        if args.category:
            cats = live[cid].get("categories") or []
            if args.category.lower() not in [c.lower() for c in cats]:
                continue
        grouped[(cid, s.get("feed") or "")].append(s)

    selected = []  # (channel_id, stream, channel_info)
    for (cid, feed), slist in grouped.items():
        best = max(slist, key=lambda s: quality_score(s.get("quality")))
        selected.append((cid, best, live[cid]))
    print(f"关联存活频道的流组: {len(grouped)} → 选取最优: {len(selected)}")
    print(f"无频道流(channel=null): {len(orphans)}")

    # 5. 构建条目: (group, name, tvg_id, tvg_logo, stream)
    #    匹配 RECOMMENDED 的频道进「★推荐」组（feed: None=任意，否则精确匹配）
    rec_feeds_by_cid = {}
    for rid, rfeed in RECOMMENDED:
        rec_feeds_by_cid.setdefault(rid, set()).add(rfeed)

    entries = []
    rec_matched = set()
    for cid, s, c in selected:
        feed = s.get("feed") or ""
        is_rec = cid in rec_feeds_by_cid and (None in rec_feeds_by_cid[cid] or feed in rec_feeds_by_cid[cid])
        if is_rec:
            group = "★推荐"
            rec_matched.add(cid)
        else:
            cats = c.get("categories") or []
            group = cats[0].capitalize() if cats else "Undefined"
        name = c.get("name") or s.get("title") or cid
        if is_rec and feed:
            name = f"{name} [{feed}]"  # 推荐组标注 feed 便于区分地区/语言
        if s.get("quality"):
            name = f"{name} ({s['quality']})"
        entries.append((group, name, cid, logo_map.get(cid, ""), s))
    rec_missing = [rid for rid, _ in RECOMMENDED if rid not in rec_matched]
    if rec_missing:
        print(f"⚠ 推荐列表中未匹配到流: {rec_missing}")

    for s in orphans:
        name = s.get("title") or s.get("url", "unknown")
        if s.get("quality"):
            name = f"{name} ({s['quality']})"
        entries.append(("Undefined", name, "", "", s))

    extra_start = len(entries)
    for e in extra:
        entries.append((e.get("group", "自定义"), e["name"], "", "", {
            "url": e["url"],
            "user_agent": e.get("user_agent"),
            "referrer": e.get("referrer"),
            "quality": None,
        }))

    total = len(entries)
    print(f"总条目: {total}")

    # 6. 可选验证
    #    手工源(extra)不验证——用户主动添加，尊重保留，可能有特殊播放条件（如 token 刷新机制）
    if args.validate:
        extra_set = set(range(extra_start, total)) if extra_start < total else set()
        auto_total = total - len(extra_set)
        print(f"并发验证 {auto_total} 自动源流（手工源 {len(extra_set)} 条保留不验证；workers={args.workers}, timeout={HTTP_TIMEOUT}s）...")
        results = [False] * total
        for i in extra_set:
            results[i] = True
        with ThreadPoolExecutor(max_workers=args.workers) as ex:
            fut_map = {ex.submit(check_stream, entries[i][4]): i for i in range(total) if i not in extra_set}
            done = 0
            for fut in as_completed(fut_map):
                results[fut_map[fut]] = fut.result()
                done += 1
                if done % 300 == 0 or done == auto_total:
                    print(f"  进度: {done}/{auto_total}", flush=True)
        dead = [(i, entries[i]) for i in range(total) if not results[i]]
        with open(project_dir / "dead.log", "w", encoding="utf-8") as f:
            for _, e in dead:
                f.write(f"{e[1]} | {e[4]['url']}\n")
        entries = [e for i, e in enumerate(entries) if results[i]]
        print(f"可用: {len(entries)}，死链: {len(dead)}（见 dead.log）")

    # 7. 写 playlist.m3u
    #    排序：「★推荐」组置顶，其他按 group+name 字母序
    def sort_key(e):
        if e[0] == "★推荐":
            return (0, "", e[1])
        return (1, e[0], e[1])
    entries.sort(key=sort_key)
    out = project_dir / "playlist.m3u"
    with open(out, "w", encoding="utf-8") as f:
        header = "#EXTM3U"
        if EPG_URL:
            header += f' url-epg="{EPG_URL}"'
        f.write(header + "\n")
        for group, name, tvg_id, tvg_logo, s in entries:
            attrs = []
            if tvg_id:
                attrs.append(f'tvg-id="{tvg_id}"')
            if tvg_logo:
                attrs.append(f'tvg-logo="{tvg_logo}"')
            attrs.append(f'group-title="{group}"')
            f.write(f'#EXTINF:-1 {" ".join(attrs)},{name}\n')
            if s.get("user_agent"):
                f.write(f"#EXTVLCOPT:http-user-agent={s['user_agent']}\n")
            if s.get("referrer"):
                f.write(f"#EXTVLCOPT:http-referrer={s['referrer']}\n")
            f.write(s["url"] + "\n")

    # 8. 统计（含透明度指标：第三方转播聚合源 / 裸 IP 明文直链）
    gc = Counter(e[0] for e in entries)
    urls = [e[4]["url"] for e in entries]
    n_relay = sum(1 for u in urls if "jmp2.uk" in u)
    n_raw_ip = sum(1 for u in urls if RAW_IP_RE.match(u))
    print(f"\n=== 输出: {out} ===")
    print(f"总频道: {len(entries)}（共 {len(gc)} 个分组）")
    print(f"第三方转播聚合源(jmp2.uk): {n_relay} | 裸 IP 明文直链: {n_raw_ip}")
    print("分组统计（前 20）:")
    for g, c in gc.most_common(20):
        print(f"  {g}: {c}")
    if not args.validate:
        print("\n提示: 含未验证流（可能有死链）。部署到电视前建议跑 --validate 清理。")

    # 写入 GitHub Actions 构建摘要（若在 CI 中），让真实数字始终可见、永不撒谎
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        lines = [
            "## mi-iptv 构建结果",
            "",
            f"- 验证模式：{'是（已清死链）' if args.validate else '否（未验证）'}",
            f"- **总频道：{len(entries)}**（{len(gc)} 个分组）",
            f"- 第三方转播聚合源（jmp2.uk）：{n_relay}",
            f"- 裸 IP 明文直链：{n_raw_ip}",
            "",
            "### 分组（前 20）",
            "",
            "| 分组 | 频道数 |",
            "| --- | ---: |",
        ]
        lines += [f"| {g} | {c} |" for g, c in gc.most_common(20)]
        with open(summary_path, "a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
