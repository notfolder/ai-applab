# 調査レポート: 社内のメール中継サーバー（SMTP）

## 1. システム概要

- システム名: 社内のメール中継サーバー（ディレクトリ名は `mail`）
- 役割: 社内のシステムの通知を送るメールサーバー。基盤は、本番環境の監視の知らせ（止まった、戻った、など）をアプリの持ち主に送る。送信だけで、受信はしない
- API の種類: SMTP（ポート 587、STARTTLS、SMTP AUTH）
- 公式ドキュメント: SMTP は RFC 5321、STARTTLS は RFC 3207、SMTP AUTH は RFC 4954。社内のメールサーバーの製品と文書は、本番のサーバーで確かめるときに調べる

## 2. 接続と認証

- 認証方式: 送信専用のアカウントのユーザー名とパスワード（SMTP AUTH）。STARTTLS で暗号化してから認証する
- 接続先: `SMTP_HOST` の `SMTP_PORT`（社内のメールサーバーは 587）
- 送信元: 基盤からの通知用の送信専用のアドレス（`MAIL_FROM`）
- 必要な環境変数: `SMTP_HOST`、`SMTP_PORT`、`SMTP_USERNAME`、`SMTP_PASSWORD`、`MAIL_FROM`、`MAIL_TEST_TO`（接続テストでだけ使う）

## 3. 接続テストの結果

実行日時: 2026-11-30（開発用の Mac）

開発用の Mac からは社内のメールサーバーに届かないため、依頼者の指示で、Mac の中にテスト用のメールサーバー（Mailpit `axllent/mailpit:latest`）を立てて確かめた。Mailpit は、STARTTLS を必須にし（自己署名の証明書）、どのユーザー名とパスワードでも受け付ける設定で起動した。テストのあと、コンテナと一時ファイルを消した。

| 確かめたこと | 方法 | 結果 |
|---|---|---|
| STARTTLS で暗号化し、認証して送れるか | Python 3 の標準ライブラリ `smtplib` で、EHLO、STARTTLS、EHLO、AUTH、送信 | 送れた（約 2 秒） |
| STARTTLS をせずに送ると断られるか | STARTTLS をせずに送信 | `530 5.7.0 Must issue a STARTTLS command first` で断られた |
| 件名と本文の日本語 | 日本語の件名と本文で送り、Mailpit の API で受け取ったメールを読む | 件名が崩れずに届いた |
| メールサーバーが示した拡張 | EHLO の応答 | STARTTLS の前: `8BITMIME`、`AUTH`、`ENHANCEDSTATUSCODES`、`SIZE`、`SMTPUTF8`、`STARTTLS`。後: `STARTTLS` 以外の同じもの |

判定: SMTP（587、STARTTLS、SMTP AUTH）で通知を送ることは実現できる。要件に進める。

残っていること:

- 社内のメールサーバーで送れるか（届くか、証明書が検証できるか、送信専用のアカウントで認証できるか）は確かめていない。本番のサーバーができたときに、そのサーバーから確かめる
- 社内のメールサーバーの製品、送信の制限、証明書の発行元は分かっていない。依頼者の回答は「制限は知らない。送るのは 1 日に数十通までなので気にしない」

## 4. オペレーション一覧

| オペレーション名 | エンドポイント | メソッド | 主要パラメータ | レスポンス概要 |
|---|---|---|---|---|
| 接続と暗号化 | `SMTP_HOST`:`SMTP_PORT` | EHLO、STARTTLS、EHLO | 基盤のホスト名 | 250（拡張の一覧）。STARTTLS は 220 のあと TLS に切り替わる |
| 認証 | 同上 | AUTH（PLAIN か LOGIN） | `SMTP_USERNAME`、`SMTP_PASSWORD` | 235 で成功。535 で認証の失敗 |
| 送信 | 同上 | MAIL FROM、RCPT TO、DATA | 送信元 `MAIL_FROM`、宛先（持ち主のメールアドレス）、件名と本文（UTF-8） | 250 で受け付け。4xx は一時的な失敗（送り直す）、5xx は恒久的な失敗 |

## 5. 連携先のデータ構造

データ構造を持たない（送信だけで、受信、保存、一覧の取得をしない）。業務エンティティは「通知のメール」だけで、基盤が作る（C）だけ。

| エンティティ | 作る | 読む | 変える | 消す |
|---|---|---|---|---|
| 通知のメール | ○ | — | — | — |

## 6. 制限事項

- 送信の制限: 社内のメールサーバーの制限は分かっていない。送るのは 1 日に数十通まで（依頼者の回答）
- タイムアウト: テスト用のメールサーバーでは、接続から送信までに約 2 秒かかった。社内のメールサーバーの値は、本番のサーバーで測る
- Microsoft 365（Exchange Online）の場合の注意（今回の社内のメールサーバーは Microsoft 365 ではない）: SMTP AUTH のユーザー名とパスワードの認証は、2026 年 12 月末から既定で切られる。最終の廃止日は 2027 年の後半に知らされる（https://techcommunity.microsoft.com/blog/exchange/updated-exchange-online-smtp-auth-basic-authentication-deprecation-timeline/4489835 、確認日 2026-11-30）

## 7. 既存ライブラリの候補

依頼者の回答: 候補も禁止のものも無い。設計の判断（`.history/20261130-production-environment/design_decisions.md`）で次のとおり決めた。

| 候補 | 採否 | 理由 |
|---|---|---|
| Python の標準ライブラリ `smtplib` | 採用（`asyncio.to_thread` で別のスレッドで動かし、その上に薄い包み `external/mail/src/mail_client.py` を作る） | 依存が増えない。接続テスト（この文書の 3）で使ったものと同じ。送るのは 1 日に数十通 |
| aiosmtplib | 採らない | 5.1.3 が最新で、5.1.2 より前に STARTTLS の脆弱性があった。https://tracker.debian.org/pkg/aiosmtplib （確認日 2026-11-30） |

承認日: 2026-11-30
