#!/usr/bin/env bash
# deploy.sh — 一键部署
# L2 文档：回家后在 Mac 上跑 `bash deploy/deploy.sh`。
#
# 职责（新模型）：
#   1. 本地生成 playlist.m3u —— 供「局域网即时观看」与「U盘离线」（方式 B/C）
#   2. 把代码/手工源改动 push 到 GitHub —— 触发 Actions 在云端构建并部署 Pages
#   3. 打印电视配置卡
# 注意：playlist.m3u 是生成物，已被 .gitignore 忽略，不进库。GitHub Pages 上的
#   版本由 Actions 独立构建（跑 --validate 清死链），不存在「本地版 vs 云端版打架」。
set -uo pipefail
cd "$(dirname "$0")/.."
PROJECT_DIR="$(pwd)"

step() { printf "\n=== [%s] %s ===\n" "$1" "$2"; }

step 1/4 "本地生成播放列表（供局域网/U盘即时观看）"
if [[ "${DEPLOY_VALIDATE:-0}" == "1" ]]; then
  echo "  (验证模式，清理死链，约 10-20 分钟)"
  python3 build_playlist.py --validate
else
  python3 build_playlist.py
  echo "  (快速模式，未验证死链。本地清死链请跑: DEPLOY_VALIDATE=1 bash deploy/deploy.sh)"
fi

step 2/4 "下载播放器 APK"
bash deploy/fetch_player.sh || true

step 3/4 "推送代码到 GitHub（触发 Actions 构建并部署 Pages）"
PAGES_URL=""
if git rev-parse --is-inside-work-tree >/dev/null 2>&1 \
   && [[ "$(git rev-parse --show-toplevel)" == "$PROJECT_DIR" ]]; then
  REMOTE=$(git remote get-url origin 2>/dev/null || echo "")
  if [[ -n "$REMOTE" ]]; then
    REPO=$(echo "$REMOTE" | sed -E 's#(git@github.com:|https://github.com/)?##; s#\.git$##')
    GH_USER=$(echo "$REPO" | cut -d/ -f1)
    REPONAME=$(echo "$REPO" | cut -d/ -f2)
    GH_USER_LC=$(echo "$GH_USER" | tr '[:upper:]' '[:lower:]')
    PAGES_URL="https://${GH_USER_LC}.github.io/${REPONAME}/playlist.m3u"
    echo "  GitHub Pages URL: $PAGES_URL"
    BRANCH=$(git branch --show-current 2>/dev/null || echo "main")
    # 只提交源码/手工源（playlist.m3u 已被 gitignore）。无改动也没关系。
    git add -A 2>/dev/null || true
    if git commit -m "update $(date +%Y-%m-%d_%H:%M)" 2>/dev/null; then
      echo "  已提交本地改动"
    else
      echo "  无源码改动需提交"
    fi
    if git push origin "$BRANCH" 2>/dev/null; then
      echo "  已推送 → Actions 将构建并部署（约 10-20 分钟后 Pages 生效）"
    else
      echo "  push 失败，请检查网络/权限/分支。也可手动: git push origin $BRANCH"
    fi
  else
    echo "  未配置 origin remote，请参考 deploy/github-pages-setup.md"
  fi
else
  echo "  当前目录不是独立 git 仓库，请参考 deploy/github-pages-setup.md 初始化"
fi

step 4/4 "生成电视配置卡"
EPG_URL="${MI_IPTV_EPG_URL:-}"
APK_FILE=$(ls deploy/apks/*.apk 2>/dev/null | head -1)
LAN_IP=$(ipconfig getifaddr en0 2>/dev/null || echo "")
{
  echo "# 小米电视配置卡（生成于 $(date '+%Y-%m-%d %H:%M')）"
  echo ""
  echo "## 方式 A：GitHub Pages URL（自动更新，需代理）"
  if [[ -n "$PAGES_URL" ]]; then
    echo "$PAGES_URL"
    echo "（云端 Actions 每日构建并清死链；首次 push 后约 10-20 分钟生效）"
  else
    echo "（未配置 GitHub Pages，见 deploy/github-pages-setup.md）"
  fi
  echo ""
  echo "## 方式 B：局域网即时（最可靠，Mac 需开机）"
  if [[ -n "$LAN_IP" ]]; then
    echo "Mac 跑: python3 -m http.server 8000"
    echo "电视填: http://${LAN_IP}:8000/playlist.m3u"
  else
    echo "Mac 跑: python3 -m http.server 8000；电视填 http://<Mac的IP>:8000/playlist.m3u"
  fi
  echo ""
  echo "## EPG 节目单 URL（可选）"
  echo "${EPG_URL:-（未配置）}"
  echo ""
  echo "## 播放器 APK"
  if [[ -n "$APK_FILE" ]]; then
    echo "$APK_FILE （拷到 U 盘 → 电视安装）"
  else
    echo "（未下载。见 deploy/fetch_player.sh 指引手动下载）"
  fi
  echo ""
  echo "## 电视端三步"
  echo "1. U 盘装播放器 APK（设置→账号与安全→允许安装未知来源应用）"
  echo "2. 打开播放器 → 添加播放列表 → URL 填方式 A 或 B 的地址"
  echo "3. 等加载（几千频道 1-2 分钟）→ 选台观看"
  echo ""
  echo "## 更新"
  echo "方式 A：无需操作，Actions 每日自动更新，电视端「刷新播放列表」即可。"
  echo "方式 B：Mac 重跑 python3 build_playlist.py，电视刷新。"
} > deploy/tv-setup-card.md

echo "  配置卡已生成: deploy/tv-setup-card.md"
printf "\n========== 电视配置卡 ==========\n"
cat deploy/tv-setup-card.md
printf "\n================================\n"
