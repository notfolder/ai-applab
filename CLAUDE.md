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
