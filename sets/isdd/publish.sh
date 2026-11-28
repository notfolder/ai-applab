#!/usr/bin/env bash
# isdd のセットを組み立てて、セットのリポジトリへ push する。
#
# 使い方: sets/isdd/publish.sh <セットのリポジトリの push 先の URL> [isdd の版（既定 v2.5.0）]
#
# セットの中身:
#   claude/skills/isdd-*/  GitHub の notfolder/isdd の、指定した版のタグの skills/ にあるスキル
#                          （gh skill install と同じく、SKILL.md があるディレクトリを丸ごと入れる）
#   claude/CLAUDE.md       このフォルダの claude/CLAUDE.md
#   first-prompt.md        このフォルダの first-prompt.md
#   README.md              取り込んだ isdd の版を書いた説明
# 中身が前の版と同じなら、コミットも push もしない。
set -euo pipefail

if [ $# -lt 1 ]; then
    echo "使い方: $0 <セットのリポジトリの push 先の URL> [isdd の版]" >&2
    exit 2
fi
PUSH_URL="$1"
ISDD_VERSION="${2:-v2.5.0}"
ISDD_REPOSITORY="https://github.com/notfolder/isdd.git"
HERE="$(cd "$(dirname "$0")" && pwd)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

echo "isdd $ISDD_VERSION を取得します"
git -c advice.detachedHead=false clone -q --depth 1 --branch "$ISDD_VERSION" "$ISDD_REPOSITORY" "$WORK/isdd"

echo "セットのリポジトリを取得します"
git clone -q "$PUSH_URL" "$WORK/set"
cd "$WORK/set"
git checkout -q -B main

# 前の版の中身を消してから入れ直す（isdd で消えたスキルやファイルを残さない）
git rm -rq --ignore-unmatch . >/dev/null
mkdir -p claude/skills
for skill_dir in "$WORK/isdd/skills"/*/; do
    [ -f "${skill_dir}SKILL.md" ] || continue
    name="$(basename "$skill_dir")"
    rsync -a --exclude "__pycache__" --exclude ".DS_Store" "$skill_dir" "claude/skills/$name/"
    echo "  スキル: $name"
done
cp "$HERE/claude/CLAUDE.md" claude/CLAUDE.md
cp "$HERE/first-prompt.md" first-prompt.md
ISDD_COMMIT="$(git -C "$WORK/isdd" rev-parse HEAD)"
cat > README.md <<EOF
# isdd のセット

要件定義書と詳細設計書を先に確定し、要件と実装の対応を追跡する開発方式（isdd）のスキルを入れるセット。

- 取り込んだ isdd: ${ISDD_REPOSITORY} の ${ISDD_VERSION}（コミット ${ISDD_COMMIT}）
- このリポジトリは、基盤のリポジトリの sets/isdd/publish.sh で作っている。手で編集しない
EOF

git add -A
if git diff --cached --quiet; then
    echo "中身は前の版と同じです。push しません"
    exit 0
fi
git -c user.name="isdd-set-publisher" -c user.email="isdd-set-publisher@localhost" \
    commit -q -m "isdd $ISDD_VERSION を取り込む"
git push -q origin main
echo "push しました: $(git rev-parse HEAD)"
