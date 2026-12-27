#!/bin/sh
# Use the same verified universal application as the standalone download.
set -eu
fail() { printf '%s\n' "$*" >&2; exit 1; }
[ "$(/usr/bin/uname -s)" = Darwin ] || fail "此入口适用于 macOS。Windows 请使用 图库.py。"
dir=$(CDPATH='' cd -P "$(/usr/bin/dirname "$0")" && pwd)
cpu=$(/usr/bin/uname -m)
case "$cpu" in arm64|x86_64) ;; *) fail "画板要求 Apple 芯片或 Intel 64 位 Mac。" ;; esac
sha=8bed5bd47ba572ecdac475f091d09c311dbb3ecb111c92c5994fae7ee4b8dfc8
base="$HOME/Library/Application Support/Cell_Data_Fig/apps"
folder="$base/$sha"
app="$folder/Cell_Data_Fig.app"
archive="$dir/Cell_Data_Fig.app.zip"
umask 077
if [ ! -d "$folder" ]; then
    [ -f "$archive" ] || fail "缺少 Cell_Data_Fig.app.zip，请恢复完整安装包。"
    found=$(/usr/bin/shasum -a 256 "$archive" | /usr/bin/awk '{print $1}')
    [ "$found" = "$sha" ] || fail "Mac 画板归档校验未通过，请重新解压原版 Skill。"
    /bin/mkdir -p "$base"
    part=$(/usr/bin/mktemp -d "$base/.install.XXXXXXXX")
    /usr/bin/ditto -x -k "$archive" "$part"
    [ -f "$part/Cell_Data_Fig.app/Contents/MacOS/Cell_Data_Fig" ] || fail "应用程序包不完整。"
    /bin/chmod 755 "$part/Cell_Data_Fig.app/Contents/MacOS/Cell_Data_Fig" "$part/Cell_Data_Fig.app/Contents/Resources/runtime/"*/bin/python3
    if [ ! -d "$folder" ]; then
        /bin/mv -n "$part" "$folder" || [ -d "$folder" ] || fail "未能保存 Mac 画板。"
    fi
fi
[ ! -L "$folder" ] && [ ! -L "$app" ] || fail "请恢复原版画板目录。"
# Validate the complete unmodified application before running either embedded executable.
(cd "$app" && /usr/bin/shasum -a 256 -c "$dir/scripts/mac_files.sha256" >/dev/null) || fail "Mac 画板缺失或已修改，请恢复原版安装。"
bin="$app/Contents/MacOS/Cell_Data_Fig"
py="$app/Contents/Resources/runtime/$cpu/bin/python3"
[ -x "$bin" ] && [ -x "$py" ] || fail "Mac 程序缺少执行权限，请用访达解压原版安装包。"
case "${1-}" in
  --prepare) printf '%s\n' "$app"; exit 0 ;;
  --self-test) exec "$bin" --self-test ;;
esac
unset PYTHONHOME PYTHONPATH QT_PLUGIN_PATH QT_QPA_PLATFORM_PLUGIN_PATH QT_QPA_PLATFORM DYLD_LIBRARY_PATH DYLD_INSERT_LIBRARIES
exec "$py" -I -s -B -X utf8 "$dir/scripts/mac_cli.py" "$@"
