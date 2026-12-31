# x402 Python サンプル

x402 Python SDK のサンプル集です。

## クイックスタート

```bash
cd clients/httpx
cp .env-local .env
# Edit .env with your EVM_PRIVATE_KEY and/or SVM_PRIVATE_KEY
uv sync --reinstall-package x402
uv run python main.py
```

## V2 SDK（推奨）

### クライアント
- **[clients/httpx/](./clients/httpx/)** - `httpx` を使った非同期 HTTP クライアント
- **[clients/requests/](./clients/requests/)** - `requests` を使った同期 HTTP クライアント
- **[clients/custom/](./clients/custom/)** - 手動での決済処理
- **[clients/advanced/](./clients/advanced/)** - フック、セレクター、ビルダーパターン

### サーバー
- **[servers/fastapi/](./servers/fastapi/)** - 決済ミドルウェア付き FastAPI サーバー
- **[servers/flask/](./servers/flask/)** - 決済ミドルウェア付き Flask サーバー
- **[servers/upfront/](./servers/upfront/)** - `upfront` 決済フロー付き `exact` スキーム（ハンドラ実行前に精算）
- **[servers/custom/](./servers/custom/)** - 手動での決済処理
- **[servers/advanced/](./servers/advanced/)** - 動的価格設定、フックなど

### ファシリテーター
- **[facilitator/](./facilitator/)** - 決済ファシリテーターサービス

## 詳細情報

- [Python SDK](../../python/x402/)
- [x402 Protocol](https://x402.org)
