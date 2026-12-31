# x402 Upfront サンプルサーバー（Python）

`exact` スキーム上で `upfront` 決済フローを示す FastAPI サーバーサンプルです。ルートハンドラが実行される**前**に、ファシリテーターがオンチェーン精算を完了させます。

実行前にオンチェーンファイナリティが必要なリソースに適しています。たとえば Solana 上の長時間処理ハンドラでは、デフォルトの `authorization` フローだと署名済みトランザクションのブロックハッシュ有効期限（約 60〜90 秒）内にハンドラを完了させる必要がありますが、`upfront` なら先に精算を確定できます。

```python
routes = {
    "GET /weather": RouteConfig(
        accepts=PaymentOption(
            scheme="exact",
            price="$0.001",
            network="eip155:84532",
            pay_to=evm_address,
            extra={"paymentFlow": "upfront"},
        ),
        description="Weather data",
        mime_type="application/json",
    ),
}
```

## トラストモデル

`upfront` では、ハンドラの実行前に支払者が資金を確定します。精算後にハンドラが失敗してもクライアントは既に支払い済みとなり、ミドルウェアは引き続き `PAYMENT-RESPONSE` ヘッダーに精算領収書を返します。

## 前提条件

- Python 3.10+
- uv（[docs.astral.sh/uv](https://docs.astral.sh/uv/getting-started/installation/) からインストール）
- 支払い受取用の有効な EVM および SVM アドレス
- 利用したい決済ネットワークに対応するファシリテーターの URL（[ファシリテーター一覧](https://www.x402.org/ecosystem?category=facilitators) を参照）

## セットアップ

1. `.env-local` を `.env` にコピーします：

```bash
cp .env-local .env
```

必要な環境変数を設定します：

- `FACILITATOR_URL` — ファシリテーターのエンドポイント URL
- `EVM_ADDRESS` — 支払いを受け取る Ethereum アドレス
- `SVM_ADDRESS` — 支払いを受け取る Solana アドレス

2. 依存関係をインストールします：

```bash
uv sync --reinstall-package x402
```

3. サーバーを起動します：

```bash
uv run python main.py
```

有料リクエストが届くと、ハンドラ実行前に精算ログが出力されます：

```
[upfront] settled (before-handler) tx=0x...
[upfront] handler running (settlement already completed)
```

## サーバーのテスト

サンプルクライアントのいずれかを使用してサーバーをテストできます：

### httpx クライアントを使用する場合

```bash
cd ../../clients/httpx
# Ensure .env is setup
uv run python main.py
```

### requests クライアントを使用する場合

```bash
cd ../../clients/requests
# Ensure .env is setup
uv run python main.py
```

402 レスポンスには `extra.paymentFlow: "upfront"` が含まれます。

## サンプルエンドポイント

このサーバーには、アクセスに Base Sepolia または Solana Devnet 上の 0.001 USDC の支払いが必要な `/weather` エンドポイントが 1 つ含まれています。天気レポートを返すハンドラの実行前に精算が行われます。
