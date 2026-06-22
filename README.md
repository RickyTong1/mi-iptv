# mi-iptv — 小米电视全频道 IPTV 一键部署

从 [iptv-org](https://github.com/iptv-org/iptv) 全量流生成 M3U 播放列表，部署到 GitHub Pages，小米电视填一个 URL 即可观看近万个全球电视台，GitHub Actions 每日自动构建（清死链）并部署。

## 一键部署（回家后跑）

```bash
cd ~/Desktop/n/mi-iptv
bash deploy/deploy.sh
```

完成后按终端打印的「电视配置卡」在电视上操作（装播放器 + 填 URL）。

**首次使用**需先建 GitHub 仓库并开启 Pages，见 [`deploy/github-pages-setup.md`](deploy/github-pages-setup.md)（5 分钟，一次性）。

## 包含什么

- **约 9000 个可用频道**：来自 iptv-org 全量（上游约 12500，过滤停播 + `--validate` 清死链后存活约 9000）
- **约 30 个分组**：News / General / Sports / Movies / Music / Kids / Documentary / Business …
- **CNN 等手工源**：见 [`extra_streams.toml`](extra_streams.toml)（第三方转播源，标注性质）
- **tvg-logo / 节目单**：自动关联频道图标；EPG 可选（环境变量配置）
- **自动更新**：GitHub Actions 每日在云端重新构建（跑 `--validate` 清死链）并部署到 Pages，电视端刷新即最新

> 上面是约数。**每次构建的真实数字**（总频道、各分组、第三方源/裸 IP 计数）见仓库 **Actions → 最近一次运行的 Summary**，由脚本自动写入，不靠手填，永不过时。

## build_playlist.py 用法

```bash
python3 build_playlist.py                # 默认不验证，秒级生成全量（12500+ 频道）
python3 build_playlist.py --validate     # 并发验证清理死链（约 10-20 分钟，部署前推荐）
python3 build_playlist.py --workers 80   # 调并发
python3 build_playlist.py --category news # 只生成某分类
python3 build_playlist.py --no-cache     # 强制重下 JSON
```

数据缓存于 `~/.cache/mi-iptv/`（24h 复用）。死链清单写入 `dead.log`。

**EPG 节目单**（可选）：`MI_IPTV_EPG_URL=https://某XMLTV bash deploy/deploy.sh`，会写入 M3U 头，播放器自动加载。

## 添加自己的频道源

编辑 [`extra_streams.toml`](extra_streams.toml)，追加：

```toml
[[stream]]
name = "我的频道"
url = "https://example.com/stream.m3u8"
group = "自定义"
```

重跑 `bash deploy/deploy.sh` 即可。

## 诚实说明

**第三方转播聚合源（重要）**：上游 iptv-org 的 `streams.json` 里有**大量**走 `jmp2.uk` 这类转播聚合域名的流（实测验证后约 1800+ 条，远不止 `extra_streams.toml` 里手工加的那 2 条 CNN）。这些是第三方转播，**授权状态未经核实，稳定性无保障**。还有约 560+ 条是裸 IP 明文 `http://` 直链（如 `http://x.x.x.x:8080`），明文传输、稳定性差。个人观看在多数司法管辖区不构成侵权（侵权主体是转播方），请知情使用。**每次构建的精确计数见 Actions Summary。**

**死链验证的局限**：CI 在 GitHub runner（境外 Azure IP）上跑 `--validate`，能清掉真死链，但**地域受限的流可能被误判删除**（在你的代理环境下本可播放）。实测净收益为正（多数死链是真死），但若发现某些台缺失，可在本地用你自己的网络环境跑 `python3 build_playlist.py --validate` 自查。

**NSFW**：iptv-org 自 2024-01-30 起停止分发 NSFW（[issue #15723](https://github.com/iptv-org/iptv/issues/15723)），上游 `streams.json` 几乎无 NSFW 流。脚本不过滤 NSFW 字段——有流即收，但从该源实际拿不到。如需须在 `extra_streams.toml` 自行添加源。

**CNN**：iptv-org 正式列表无 CNN 官方可用流（付费内容）。`extra_streams.toml` 里的 `jmp2.uk` 流是第三方转播，性质同上。

## 文档

- [`deploy/github-pages-setup.md`](deploy/github-pages-setup.md) — 首次配置 GitHub Pages（一次性）
- [`deploy/deploy.sh`](deploy/deploy.sh) — 一键部署脚本
- [`deploy/fetch_player.sh`](deploy/fetch_player.sh) — 下载播放器 APK
- [`docs/xiaomi-tv-setup.md`](docs/xiaomi-tv-setup.md) — 小米电视装播放器 + 加载 M3U 图文
