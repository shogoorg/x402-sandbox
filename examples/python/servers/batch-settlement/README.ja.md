# x402 Batch-Settlement FastAPI サーバーサンプル

Base Sepolia 上の **batch-settlement（バッチ精算）** EVM スキームで保護された、従量課金制の `/weather` エンドポイントを提供する FastAPI サーバーです。

クライアントはまず USDC デポジットによってオンチェーンの支払いチャネルを開設します。それ以降のリクエストは署名付きバウチャーによってオフチェーンで課金され、サーバーの非同期 `BatchSettlementChannelManager` が定期的にまとめてオンチェーン請求・精算を行います。アイドル状態のチャネルは 3 分後に協調返金（cooperative refund）されます。

この FastAPI サンプルでは `HTTPFacilitatorClient` と `create_channel_manager` を使用します。
Flask などの同期サーバーでは、`HTTPFacilitatorClientSync` と `create_channel_manager_sync`（`BatchSettlementChannelManagerSync`）を使用してください。

### ファシリテーター管理カストディ（Facilitator-managed custody）

`VOUCHER_STORE_MODE=facilitator` を設定し、`/supported` で `voucherManager: ["server", "facilitator"]` を広告するファシリテーター（例: バウチャーストアを有効にした Go ファシリテーター）に `FACILITATOR_URL` を向けると、サーバーはパススルー動作になります。すべてのバウチャーがファシリテーターの `/verify` と `/settle` を経由し、請求・精算・返金のスケジュール管理もファシリテーター側が行うため、サーバー内でチャネルマネージャは動作しません。

```python
BatchSettlementEvmSchemeServerConfig(
    voucher_store_mode="facilitator",
    refund_authorizer_signer=refund_signer,  # or rely on the facilitator's delegatedRefund: true
)
```

## セットアップ

```bash
uv sync --reinstall-package x402
```

## 環境変数

| 変数 | 必須 | 説明 |
| --- | --- | --- |
| `EVM_ADDRESS` | はい | 受取側アドレス（チェックサム付き hex）。 |
| `FACILITATOR_URL` | はい | batch-settlement 対応ファシリテーターの URL。 |
| `EVM_RECEIVER_AUTHORIZER_PRIVATE_KEY` | いいえ | ローカルの受信側オーソライザー秘密鍵。デフォルトはファシリテーター。`VOUCHER_STORE_MODE=facilitator` とは併用不可。 |
| `VOUCHER_STORE_MODE` | いいえ | ファシリテーター管理カストディを使う場合は `facilitator` を指定。デフォルトはサーバー自己管理（`self`）。 |
| `EVM_REFUND_AUTHORIZER_PRIVATE_KEY` | いいえ | マネージドモード専用：ファシリテーターが `delegatedRefund: true` を広告しない場合に協調返金へ署名するための鍵。 |
| `STORAGE_DIR` | いいえ | 再起動をまたいでチャネル状態を永続化するディレクトリ。 |
| `DEFERRED_WITHDRAW_DELAY_SECONDS` | いいえ | 自己管理チャネルの出金遅延時間（デフォルト `86400` 秒）。マネージドモードでは無視されます（ファシリテーターが `withdrawDelay` を広告）。 |
| `PORT` | いいえ | 待受ポート（デフォルト `4021`）。 |

## 実行

```bash
uv run python main.py
```

## エンドポイント

- `GET /weather` — 課金保護あり。`$0.01` の 1〜100% のランダムな従量課金。すべての 402 レスポンスにはクライアントがチャネルデポジット額を決めるための `extra.minDeposit`（SDK デフォルトは `10 × amount`）も含まれます。ルートごとに `accepts.extra.minDeposit`（デフォルト資産なら `"$0.10"`、または最小単位の文字列）で上書き可能です。これはあくまでヒントであり、`enforce_min_deposit=True` を設定しない限り少額デポジットを拒否しません。
- `GET /health` — 課金保護なし。
