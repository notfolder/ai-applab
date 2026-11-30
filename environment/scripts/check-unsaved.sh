#!/bin/bash
# 削除の前の確認。作業フォルダか worktree のフォルダに Git に保管していない変更があれば unsaved、
# 無ければ clean と出す。
# 引数は作業フォルダと worktree のフォルダ（省けば作業フォルダは /workspace、worktree のフォルダは調べない）。
# 作業フォルダは、そのものと、その直下のフォルダを 1 つずつ調べる。worktree のフォルダは直下のものを 1 つずつ調べる。
set -u
WORKSPACE="${1:-/workspace}"
WORKTREES="${2:-}"

# フォルダが Git のリポジトリ（worktree を含む）の最上位かどうか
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

# 作業フォルダが保管済みか（そのものが保管済みか、Git で管理していなければ直下のフォルダがすべて保管済み）
workspace_saved() {
  if is_saved "$WORKSPACE"; then
    return 0
  fi
  if is_repo_root "$WORKSPACE"; then
    return 1
  fi
  local entry
  for entry in "$WORKSPACE"/*; do
    if [ ! -d "$entry" ] || ! is_saved "$entry"; then
      return 1
    fi
  done
  return 0
}

# worktree のフォルダの直下のものがすべて保管済みか。フォルダが無ければ調べない
worktrees_saved() {
  [ -n "$WORKTREES" ] && [ -d "$WORKTREES" ] || return 0
  local entry
  for entry in "$WORKTREES"/*; do
    if [ ! -d "$entry" ] || ! is_saved "$entry"; then
      return 1
    fi
  done
  return 0
}

shopt -s dotglob nullglob
if workspace_saved && worktrees_saved; then
  echo clean
else
  echo unsaved
fi
