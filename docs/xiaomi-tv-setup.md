# 小米电视配置指南

国行小米电视（HyperOS/MIUI）无 Google Play，需 U 盘 sideload 安装播放器。全屋科学上网已具备，电视直连即可访问境外流。

## 1. 安装播放器

### 1.1 下载 APK

```bash
cd ~/Desktop/n/mi-iptv
bash deploy/fetch_player.sh
```

若未配置 `PLAYER_APK_URL`，脚本会打印官方下载指引。从官网下载 APK 后放到 `deploy/apks/`。

**推荐播放器**（按推荐度）：

| 播放器 | 费用 | 说明 |
|--------|------|------|
| **IPTV Smarters Pro** | 免费 | 推荐，支持 M3U URL + EPG，界面友好 |
| TiviMate | 免费版限 150 频道 | 功能最强，但免费版对万级频道列表有限制 |
| Perfect Player | 免费 | 轻量稳定 |

> 国行电视避开「电视家」等国内灰产 App——它们内置未授权源且频繁失效。

### 1.2 U 盘安装

1. 把 `deploy/apks/*.apk` 拷到 U 盘（FAT32/exFAT 格式）
2. 电视：**设置 → 账号与安全 → 允许安装未知来源应用**（开启）
3. U 盘插入电视 → 打开电视自带的「文件管理」→ 找到 APK → 安装
4. 安装完成打开播放器，授予必要权限

## 2. 加载播放列表

三种方式按可靠度排序：

### 方式 A（推荐）：GitHub Pages URL

`bash deploy/deploy.sh` 完成后，电视配置卡里的 URL：

```
https://<你的用户名>.github.io/mi-iptv/playlist.m3u
```

在播放器里：添加播放列表 → 选「URL」→ 粘贴上面地址 → 加载。

- 依赖全屋代理（已具备）
- 首次 push 后约 10-20 分钟 Actions 构建完成才生效；之后每日自动更新（云端已清死链），电视端「刷新播放列表」即最新
- 想立刻看不想等？用下面**方式 B 局域网**

### 方式 B：局域网（最可靠，不依赖外网）

Mac 上：

```bash
cd ~/Desktop/n/mi-iptv
python3 -m http.server 8000
```

电视播放器填：`http://<Mac 的局域网 IP>:8000/playlist.m3u`

- 查 Mac IP：`ipconfig getifaddr en0`
- 要求 Mac 开机并跑着 http.server
- 更新：Mac 上重跑 `python3 build_playlist.py`，电视刷新即可

### 方式 C：U 盘本地（离线）

拷 `playlist.m3u` 到 U 盘 → 播放器选「本地文件」加载。

- 最简单，但不能自动更新

## 3. 使用与更新

- 首次加载 1 万+ 频道需 1-2 分钟
- 用「分组」按 News/Sports/Movies 等分类浏览
- **更新**：方式 A 无需操作（GitHub Actions 每日自动），电视端在播放器设置里点「刷新播放列表」即可拿到最新
- 个别台偶尔卡顿/失效属正常（流上游波动），重跑 `python3 build_playlist.py --validate` 可清理死链

## 故障排查

| 问题 | 解决 |
|------|------|
| 播放列表加载失败 | 确认 URL 在浏览器能打开；电视网络能访问境外（代理生效） |
| 某台播放卡顿/黑屏 | 换该频道的其他 feed，或等下次更新；个别流上游不稳 |
| 全部台打不开 | 检查全屋代理是否对电视生效；改用方式 B 局域网 |
| 频道太多卡 | 用 `--category` 只生成感兴趣分类，或播放器里收藏常用台 |
