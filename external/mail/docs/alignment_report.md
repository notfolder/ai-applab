# 要件整合確認レポート: 社内のメール中継サーバー（SMTP）

## 1. 入力した要件の識別情報

- 変更要件定義書 `.history/20261130-production-environment/change_requirements.md`（作成日 2026-11-30）
- 既存要件定義書 `docs/requirements.md`
- 調査レポート `external/mail/docs/research.md`

## 2. 一致している要件の一覧

| 要件 | 外部仕様・接続テストとの照合 |
|---|---|
| `RQ-EX-SEND-NOTIFICATION-EMAIL` | ポート 587、STARTTLS、SMTP AUTH での送信は、テスト用のメールサーバーで確かめた。STARTTLS をしないと 530 で断られることも確かめた |
| `RQ-FT-NOTIFY-BY-EMAIL`、`RQ-FT-NOTIFICATION-EMAIL-CONTENT` | 日本語の件名と本文が崩れずに届くことを確かめた（メールサーバーは `SMTPUTF8` と `8BITMIME` を示した） |
| `RQ-FT-RETRY-NOTIFICATION-EMAIL` | SMTP の 4xx（一時的な失敗）と、接続できないときに送り直す扱いは、SMTP の仕様（RFC 5321）に合う。5xx でも送り直すが、3 回で止まるので、メールサーバーの負担にはならない |
| `RQ-DT-PRODUCTION-SECRET-PROTECTION`、`RQ-DT-SETTINGS-FILE` | 接続情報は `.env` の `SMTP_HOST`、`SMTP_PORT`、`SMTP_USERNAME`、`SMTP_PASSWORD`、`MAIL_FROM` に置く（`external/mail/.env.example`） |
| `RQ-OP-CONFIRM-MAIL-ON-SERVER` | 社内のメールサーバーでの確認が残っていることを、運用要件として書いた |

## 3. 不整合な要件の一覧（不足・矛盾・過剰）

| 種類 | 内容 |
|---|---|
| 不足 | 無し |
| 矛盾 | 無し |
| 過剰 | 無し。受信、送信の記録の保存、送信数の制御は、要件に入れていない（依頼者の回答「送るのは 1 日に数十通までなので気にしない」） |

## 4. 修正方針

不整合が無いので、直すものは無い。

## 5. 修正後の確認結果

直したものは無い。

## 6. 設計に進めるかの判定

進める。ただし、社内のメールサーバーで送れるか（届くか、証明書を検証できるか、送信専用のアカウントで認証できるか、送信の制限）は確かめていない。`RQ-OP-CONFIRM-MAIL-ON-SERVER` のとおり、本番の Linux サーバーで基盤を動かし始めるときに確かめる。
