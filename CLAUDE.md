# このプロジェクトの決まり

claudecodeui（Claude Code をブラウザから使う画面）を社内展開するための基盤を作る。
要件は `docs/requirements.md`、連携先の調査は `external/*/docs/`、経緯は `.history/` にある。

- **isdd で進める。** 要件と設計の変更は isdd-spec、実装は isdd-build を使う。
- **claudecodeui には手を加えない。** 公開されている配布物をそのまま使う。
- **接続確認の対象は、基盤そのものが接続する相手だけ。** コンテナの中の道具が利用者の認証情報で接続する相手（GitHub、GitLab、LiteLLM）は対象にしない。
- **接続先と認証情報は `.env` だけに書く。** IP アドレス、ホスト名、共有名、キーを、文書・コード・会話・コミットに書かない。
- **評価用コンテナ（`claudecodeui-eval`）には、個人の月額契約のログイン情報が入っている。** テストで触る前に内容を示して承認を得て、作ったものは消す。
- **この Mac でコンテナから LAN 上の機器に届かないときは、macOS の「ローカルネットワーク」で OrbStack の許可を切り替えてもらう。** 再起動のあとに効かなくなることがある。
- **実装は `docs/detail_design.md` と `.history/20261128-platform-initial-build/tasks.md` に従う。** E2E の real モードは NAS に書き込むので、実行の前に内容を示して承認を得る。

<!-- isdd-setup:begin -->
## isdd トレーサビリティ規則（isdd-setup が管理する。手で編集しない）

- 仕様とコードの対応は `docs/trace_map.md`（対応表）で管理する。コードに要件 ID や設計 ID を書かない。
- クラス・ソースファイル（公開関数はクラスかファイルの登録で足りる）を追加、改名、削除したら、同じ作業の中で `docs/trace_map.md` の行を更新する。E2E テストは `DS-TS-*` の行でテスト関数に結ぶ。
- コードを変更した作業の終わりに `bash scripts/isdd/check.sh` を実行する（対応表と、`scripts/isdd/dependencies.json` の依存の規則を確かめる）。エラーが出たら直してから作業を終える。警告は報告に含める。
- 設計要素を増やす必要があれば、コードを書く前に `docs/detail_design.md` を更新する。設計 ID の採番は `isdd-spec` の責務で、実装中に ID を作らない。
- `docs/active_change` がある間は変更の実装中。そこに書かれた変更のディレクトリの変更要件定義書・変更設計書を正本に重ねて読む。正本への反映は実装後に `isdd-build` の実装後レビューが行う。
<!-- isdd-setup:end -->
