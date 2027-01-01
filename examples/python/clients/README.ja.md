# x402 Python v2 クライアントサンプル

このディレクトリには、異なる Python HTTP クライアントで x402 v2 SDK を使用する方法を示すサンプルが含まれています。

## 利用可能なサンプル

| ディレクトリ | HTTP クライアント | パターン |
|--------------|-------------------|----------|
| [httpx/](./httpx/) | httpx | 非同期（Async） |
| [requests/](./requests/) | requests | 同期（Sync） |
| [mcp-chatbot-adk/](./mcp-chatbot-adk/) | Google ADK + MCP | 非同期 CLI チャットボット |
| [mcp-agent-adk/](./mcp-agent-adk/) | `agents-cli` + Google ADK + MCP | 非同期 `BaseToolset` / A2A / Cloud Run |

## クイックスタート

1. HTTP クライアントを選択します（非同期なら `httpx`、同期なら `requests`）
2. サンプルディレクトリへ移動します
3. 各 README のセットアップ手順に従います

### httpx（非同期）

```bash
cd httpx
cp .env-local .env
# Edit .env with your EVM_PRIVATE_KEY and/or SVM_PRIVATE_KEY
uv sync --reinstall-package x402
uv run python main.py
```

### requests（同期）

```bash
cd requests
cp .env-local .env
# Edit .env with your EVM_PRIVATE_KEY and/or SVM_PRIVATE_KEY
uv sync --reinstall-package x402
uv run python main.py
```

## 含まれる機能

- **402 の自動処理** - 決済処理はアプリコードに対して透過的に実行
- **支出制御** - 認識されたペッグ資産に対するデフォルト `$1` USD 上限（[advanced サンプル](./advanced/) を参照）
- **EVM 決済** - `EthAccountSigner` と `register_exact_evm_client` を使用
- **決済レスポンスの抽出** - 精算確認情報のデコード方法を表示
- **環境変数バリデーション** - 必須設定の有無をチェック

## アーキテクチャ

両サンプルとも同じパターンに従います：

```python
from x402 import x402Client
from x402.mechanisms.evm.exact.register import register_exact_evm_client
from x402.mechanisms.evm.signers import EthAccountSigner

# 1. Create account
account = Account.from_key(private_key)

# 2. Create x402 client
client = x402Client()

# 3. Register EVM payment scheme
register_exact_evm_client(client, EthAccountSigner(account))

# 4. Use with your preferred HTTP client
# ... httpx or requests ...
```

## 詳細情報

- [x402 Python SDK](../../../python/x402/)
- [x402 Protocol](https://x402.org)
