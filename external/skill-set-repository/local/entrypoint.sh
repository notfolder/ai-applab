#!/bin/sh
# テスト用のセットのリポジトリ（中身が無ければ最初の版を作る）を用意して配信する。
set -eu
REPO=/srv/git/applab-test-set.git
mkdir -p /var/www /srv/git
if [ ! -d "$REPO" ]; then
  git init -q --bare --initial-branch=main "$REPO"
  git -C "$REPO" config http.receivepack true
  WORK="$(mktemp -d)"
  git clone -q "$REPO" "$WORK/set"
  cd "$WORK/set"
  mkdir -p claude/skills/sample-skill workspace
  printf -- '---\nname: sample-skill\ndescription: テスト用のスキル\n---\nテスト用のスキルです。\n' > claude/skills/sample-skill/SKILL.md
  printf '{"hooks": {"SessionStart": []}}\n' > claude/settings.json
  printf '# テスト用のセット\n\n利用者の設定フォルダに置く指示です。\n' > claude/CLAUDE.md
  printf '# テスト用のセット\n\nこの作業フォルダは、テスト用のセットで用意しました。\n' > workspace/CLAUDE.md
  printf '要件定義を始めてください。まず、利用者に作りたいアプリを質問してください。\n' > first-prompt.md
  git add -A
  git -c user.name=set-repo -c user.email=set-repo@example.test commit -q -m "最初の版"
  git push -q origin main
  cd /
  rm -rf "$WORK"
fi
exec lighttpd -D -f /etc/lighttpd/lighttpd.conf
