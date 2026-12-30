# x402 Batch-Settlement httpx クライアントサンプル

batch-settlement で保護されたリソースに対して連続で複数回支払いを行う非同期 `httpx` クライアントです。最初のリクエストで USDC デポジットによるオンチェーンチャネルを開設し、以降のリクエストは同じチャネルに対するオフチェーン署名バウチャーで支払います。オプションで最後に協調返金（cooperative refund）を実行し、未使用のチャネル残高を回収できます。

## セットアップ

```bash
uv sync --reinstall-package x402
```

## デポジットポリシー

サーバーが有効な `extra.minDeposit` ヒントを返した場合はその金額をデポジットし、それ以外の場合は `amount × DEPOSIT_MULTIPLIER`（デフォルト `5`、最小 `3`）をデポジットします。

`x402Client` の支出制御（spend controls）は引き続き各リクエストの `amount` を制限します（USDC のデフォルト上限は `$1`）。同じ上限値がエスクロー上限にも適用されます：

`maxDeposit = maxAmountPerPayment × depositMultiplier`

そのため、デフォルトの `$1` 上限と倍率 `5` の場合、ロックされる金額は最大 `$5` となります。`spend_controls=False`（または上限未設定の資産）の場合はデポジット上限も無制限になります。

アプリ固有の制御が必要な場合のみ `deposit_strategy` を使用してください：

- **`None`** — SDK のデフォルト（コンテキスト内の `deposit_amount`）を使用。
- **`False`** — このデポジット試行をスキップ。
- **最小単位の文字列または `int`** — カスタム金額。**`minimum_deposit_amount` 以上**である必要があり、支出上限が設定されている場合は `max_deposit` も遵守されます。

## 環境変数

| 変数 | 必須 | 説明 |
| --- | --- | --- |
| `RESOURCE_SERVER_URL` | はい | リソースサーバーのベース URL（例: `http://localhost:4021`）。 |
| `EVM_PRIVATE_KEY` | はい | クライアント（支払元）の秘密鍵。 |
| `ENDPOINT_PATH` | いいえ | 保護リソースのパス（デフォルト `/weather`）。 |
| `EVM_VOUCHER_SIGNER_PRIVATE_KEY` | いいえ | バウチャー署名専用の鍵（`payerAuthorizer`）。デフォルトは `EVM_PRIVATE_KEY`。 |
| `EVM_RPC_URL` | いいえ | EVM JSON-RPC エンドポイント。デフォルトは `https://sepolia.base.org`。 |
| `CHANNEL_SALT` | いいえ | チャネル ID 導出用の 32 バイト hex ソルト。デフォルトは全ゼロ。ファシリテーター管理の 402 に `refundAuthorizer` が含まれる場合、SDK は下位 96 ビットのみをチャネルインデックスとして使用します。 |
| `DEPOSIT_MULTIPLIER` | いいえ | `extra.minDeposit` 未指定時のデポジット倍率（`amount ×` 倍率）、およびロック上限（`spendCap ×` 倍率）。**3 以上の整数**、デフォルト `5`。 |
| `STORAGE_DIR` | いいえ | ファイルベースでチャネル状態を永続化するディレクトリ。デフォルトはインメモリ。 |
| `NUMBER_OF_REQUESTS` | いいえ | 実行する有料リクエストの回数（デフォルト `3`）。 |
| `REFUND_AFTER_REQUESTS` | いいえ | `true` にすると最後に協調返金を実行。 |
| `REFUND_AMOUNT` | いいえ | 一部返金する場合の最小単位トークン額。省略すると全額返金。 |

## 実行

```bash
uv run python main.py
```
