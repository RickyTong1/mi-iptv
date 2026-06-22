#!/usr/bin/env bash
# fetch_player.sh — 下载 IPTV 播放器 APK（可选，用于小米电视 sideload）
# L2 文档：从用户指定的 URL 下载 APK，校验 magic（PK）防劫持。
#          未配置 URL 时打印官方下载指引，不阻塞 deploy.sh。
#
# 用法：
#   PLAYER_APK_URL=https://官方直链 bash deploy/fetch_player.sh
set -uo pipefail
cd "$(dirname "$0")"
mkdir -p apks

APK_URL="${PLAYER_APK_URL:-}"
TARGET="apks/iptvsmarters.apk"

if [[ -z "$APK_URL" ]]; then
  echo "未设置 PLAYER_APK_URL 环境变量。"
  echo "请手动下载播放器 APK 后放到 deploy/apks/，推荐："
  echo "  - IPTV Smarters Pro（免费，推荐）: https://www.iptvsmarters.com/"
  echo "  - TiviMate（功能强，免费版有限制）: https://play.google.com/store/apps/details?id=ar.tvplayer.tv"
  echo "    （国行无 Play，需从 APKMirror 等可信源下载 APK）"
  echo "  - Perfect Player: https://wwwperfectplayer.com/"
  echo ""
  echo "找到直链后可自动下载："
  echo "  PLAYER_APK_URL=https://... bash deploy/fetch_player.sh"
  exit 0
fi

echo "下载 APK: $APK_URL"
if ! curl -fsSL -m 180 -o "$TARGET" "$APK_URL"; then
  echo "✗ 下载失败（URL 失效或网络问题）"
  exit 1
fi

# 校验 magic：APK 是 ZIP，前4字节应为 50 4B 03 04（PK\x03\x04）
magic=$(head -c 4 "$TARGET" | od -An -tx1 | tr -d ' \n')
if [[ "$magic" == "504b0304" ]]; then
  SIZE=$(du -h "$TARGET" | cut -f1)
  echo "✓ 下载成功，有效 APK/ZIP: $TARGET ($SIZE)"
  echo "  拷贝到 U 盘后在小米电视安装。"
else
  echo "✗ 下载文件非有效 APK（magic=$magic，应为 504b0304）。可能被劫持或 URL 返回 HTML。"
  echo "  文件已删除，请核对 URL 后重试。"
  rm -f "$TARGET"
  exit 1
fi
