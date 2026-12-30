# x402 Batch-Settlement ファシリテーターサンプル

Base Sepolia 上で **batch-settlement（バッチ精算）** EVM 決済の検証と精算を行う最小構成の FastAPI ファシリテーターです。リポジトリ内の batch-settlement サーバーおよびクライアントサンプルと組み合わせて使用します。

## セットアップ

```bash
uv sync --reinstall-package x402
```

## 環境変数

| 変数 | 必須 | 説明 |
| --- | --- | --- |
| `EVM_PRIVATE_KEY` | はい | ファシリテーターの EVM 秘密鍵（ガス代を支払い、トランザクションを送信）。 |
| `EVM_RPC_URL` | いいえ | デフォルトは `https://sepolia.base.org`。 |
| `EVM_RECEIVER_AUTHORIZER_PRIVATE_KEY` | いいえ | 受信側オーソライザー鍵。デフォルトは `EVM_PRIVATE_KEY`。 |
| `PORT` | いいえ | 待受ポート（デフォルト `4022`）。 |

## 実行

```bash
uv run uvicorn main:app --port 4022
```

## エンドポイント

- `POST /verify`
- `POST /settle`
- `GET  /supported`
- `GET  /health`
