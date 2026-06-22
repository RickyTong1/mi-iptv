# GitHub Pages 首次配置指引

让 `playlist.m3u` 通过一个公开 URL 被小米电视访问，配合 GitHub Actions 每日自动更新。

## 前提

- 一个 GitHub 账号（免费版 Pages 仅支持**公开仓库**）
- 本机已装 git（`git --version` 能跑）

## 步骤

### 1. 在 GitHub 建公开仓库

- 访问 https://github.com/new
- Repository name：如 `mi-iptv`
- 选 **Public**（Pages 免费版要求公开）
- **不要**勾选 Initialize with README（本地已有内容）
- 点 Create repository

### 2. 本地关联并首次推送

```bash
cd ~/Desktop/n/mi-iptv
git init
git add .
git commit -m "init: mi-iptv"
git branch -M main
git remote add origin git@github.com:<你的用户名>/mi-iptv.git
# 或用 https: git remote add origin https://github.com/<你的用户名>/mi-iptv.git
git push -u origin main
```

### 3. 开启 GitHub Pages（用 GitHub Actions 部署）

- 仓库页面 → **Settings** → 左侧 **Pages**
- Source → **GitHub Actions**（**不是** "Deploy from a branch"）
- 不需要选分支。`playlist.m3u` 是生成物，**不进仓库**，由 Actions 在云端构建后直接部署。

> 用 `gh` 一条命令也能开启（本仓库脚本用的方式）：
> `gh api -X POST repos/<你的用户名>/mi-iptv/pages -f build_type=workflow`

### 4. 触发首次构建与验证

- 推送代码后，Actions 里的 **Build & Deploy Playlist** 会自动跑（约 10-20 分钟，含 `--validate` 清死链）。
- 也可在 **Actions** 页面手动 **Run workflow**。
- 完成后浏览器打开 `https://<你的用户名>.github.io/mi-iptv/playlist.m3u`，应看到 M3U 文本内容。
- 每次运行的真实统计（频道数/分组/第三方源计数）见该次运行的 **Summary**。

之后每天定时（及 push 构建逻辑改动时）自动重建并部署，电视端「刷新播放列表」即最新。

## 注意

- 仓库公开意味着部署出的 `playlist.m3u` 任何人可访问。内含的频道流 URL 本就是公开的，无敏感信息。
  如不想公开，改用局域网方式（`docs/xiaomi-tv-setup.md` 方式 B），但失去自动更新。
- `extra_streams.toml` 会进仓库。如手工源含敏感信息（token 等），加进 `.gitignore`。
- `playlist.m3u` / `dead.log` 已被 `.gitignore` 忽略——它们是生成物，不应进 git 历史。
