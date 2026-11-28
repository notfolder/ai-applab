#!/bin/bash
# 削除の前の確認。作業フォルダに Git に保管していない変更があれば unsaved、無ければ clean と出す。
# 作業フォルダそのものと、その直下のフォルダを 1 つずつ調べる。
set -u
WORKSPACE="${1:-/workspace}"

# フォルダが Git のリポジトリの最上位かどうか
is_repo_root() {
  local dir="$1" top
  top="$(git -C "$dir" rev-parse --show-toplevel 2>/dev/null)" || return 1
  [ "$top" = "$(cd "$dir" && pwd -P)" ]
}

# 保管済み: 空のフォルダ、または、コミットしていない変更もリモートに無いコミットも無いリポジトリ
is_saved() {
  local dir="$1"
  if [ -z "$(ls -A "$dir" 2>/dev/null)" ]; then
    return 0
  fi
  is_repo_root "$dir" || return 1
  [ -z "$(git -C "$dir" status --porcelain 2>/dev/null)" ] || return 1
  [ -z "$(git -C "$dir" log --branches --not --remotes --oneline -n 1 2>/dev/null)" ] || return 1
  return 0
}

if is_saved "$WORKSPACE"; then
  echo clean
  exit 0
fi
if is_repo_root "$WORKSPACE"; then
  echo unsaved
  exit 0
fi

shopt -s dotglob nullglob
for entry in "$WORKSPACE"/*; do
  if [ ! -d "$entry" ] || ! is_saved "$entry"; then
    echo unsaved
    exit 0
  fi
done
echo clean
