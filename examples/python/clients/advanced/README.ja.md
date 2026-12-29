# Advanced Python クライアントサンプル

このディレクトリには、EVM・SVM・TVM ネットワークに対応したフック、カスタムセレクター、ビルダーパターン、および支出制御を示す高度な x402 クライアントサンプルが含まれています。

## 前提条件

- Python 3.11+
- 少なくとも 1 つの署名者設定：
  - テストネット残高のある EVM 秘密鍵（例: Base Sepolia）
  - Solana Devnet 残高のある SVM 秘密鍵
  - TON テストネット残高およびテストネット USDT のある TVM 秘密鍵
- 稼働中の x402 リソースサーバー（例: FastAPI サンプルサーバー）

TVM 支払元ウォレットに資金を入れるには、手数料用のテストネット TON を [@testgiver_ton_bot](https://t.me/testgiver_ton_bot) から取得し、[テストネット USDT 送金リンク](https://app.tonkeeper.com/transfer/kQDNUDJC0iQvJoZp0ml-YteL1NtTXKphU03CTI5v4VtBhGYs?amount=49000000&bin=te6cckEBAQEAFgAAKClXdJkAAAAAAAAAAAAAAAAAmJaAhDUekg) を開くか、以下の QR コードをスキャンしてテストネット USDT を取得してください：
<img width="228" height="228" alt="QR code for the testnet USDT transfer link" src="https://github.com/user-attachments/assets/da09ad03-388d-4960-88bf-afbacf4a7c65" />

## セットアップ

1. **依存関係のインストール：**

   ```bash
   cd examples/python/clients/advanced
   uv sync --reinstall-package x402
   ```

2. **環境変数の設定：**

   ```bash
   cp .env-local .env
   # .env を編集し、1 つ以上の署名者認証情報を追加
   ```

3. **テストサーバーの起動**（別ターミナル）：

   ```bash
   cd examples/python/servers/fastapi
   uv sync --reinstall-package x402 && uv run uvicorn main:app --port 4021
   ```

## サンプルの実行

CLI を使って特定のサンプルを実行します：

```bash
# 特定のサンプルを実行
uv run python all_networks.py
uv run python index.py hooks
uv run python index.py preferred_network
uv run python index.py builder_pattern
uv run python index.py spend_controls

# すべてのサンプルを実行
uv run python index.py all

# 利用可能なサンプル一覧を表示
uv run python index.py --list
```

または各ファイルを直接実行することもできます：

```bash
uv run python all_networks.py
uv run python hooks.py
uv run python preferred_network.py
uv run python builder_pattern.py
uv run python spend_controls.py
```

## サンプル概要

### 0. 全ネットワーク (`all_networks.py`)

TVM を含め、サポートされているすべてのネットワークをオプションのチェーン設定付きで登録する方法を示します。

### 1. フック (`hooks.py`)

ログ出力、バリデーション、エラーリカバリのための決済ライフサイクルフックを示します：

- `on_before_payment_creation` - 支払い作成前に呼ばれ、中断可能
- `on_after_payment_creation` - 支払い作成成功後に呼ばれる
- `on_payment_creation_failure` - 失敗時に呼ばれ、リカバリ可能

**ユースケース：**
- デバッグ用の決済イベントログ記録
- 支払い許可前のカスタムバリデーション
- メトリクスおよび分析データの収集
- フォールバックペイロードによるエラーリカバリ

### 2. 優先ネットワーク (`preferred_network.py`)

カスタムの支払い要件セレクターを実装する方法を示します：

- ネットワークの優先順位を定義（例: L1 より L2 を優先）
- 優先ネットワークが使えない場合は対応可能な代替候補へ自動フォールバック
- コスト最適化やユーザー設定に有用

**ユースケース：**
- 手数料の安いネットワークを優先（Base > Ethereum）
- ユーザーが設定可能なネットワーク優先度
- ネットワーク選択機能を持つウォレット UI

### 3. ビルダーパターン (`builder_pattern.py`)

ネットワーク別のスキーム登録を示します：

- ネットワークごとに異なる署名者を設定
- ワイルドカード（`eip155:*`）と特定ネットワーク上書き（`eip155:1`）の併用
- メインネットとテストネットでの鍵の分離

**ユースケース：**
- 本番環境と開発環境での鍵の分離
- マルチネットワークウォレット対応
- ネットワーク固有の署名者設定

### 4. 支出制御 (`spend_controls.py`)

デフォルトでは、クライアントは認識されたペッグ資産の上限を `$1` に制限し、それ以外のトークンをすべて拒否します。上限を引き上げたり、デフォルト以外のトークンを許可するには `spend_controls` を使用します。

```python
client = x402Client.from_config(
    x402ClientConfig(
        schemes=[SchemeRegistration(network="eip155:*", client=ExactEvmScheme(signer))],
        spend_controls={
            "max_amount_per_payment": "$1",  # default USD cap on recognized pegged assets
            "allowed_assets": [
                # opt-in non-default with atomic cap
                {"network": "eip155:*", "asset": "0xCustomToken", "max_amount_per_payment": "2000000"},
                # opt-in non-default uncapped
                {"network": "eip155:*", "asset": "0xOtherToken"},
                # override USD cap for a default asset by ticker (or on-chain id)
                {"network": "eip155:*", "asset": "USDC", "max_amount_per_payment": "1000000"},
            ],
        },
    )
)
```

| 制御項目 | 目的 |
| --- | --- |
| `max_amount_per_payment` | 認識されたペッグ資産の USD 上限（デフォルト `$1`）。`False` で上限解除。 |
| `allowed_assets` | デフォルト外トークンのオプトイン許可。`{ network, asset }`（任意で最小単位の `max_amount_per_payment`）のリスト、または `True` で全資産を許可。 |
| `spend_controls: False` | すべての支出制御を無効化。UI で明示確認するフロー（ペイウォール等）でのみ使用してください。 |

**ユースケース：**

- 悪意ある 402 レスポンスや上限未設定のカスタムトークンに対する支出制限
- ステーブルコインの USD 上限を維持したまま、特定のカスタムトークンを許可
- 全体の上限を上げずに特定のティッカー（例: PYUSD）だけ上限を上書き

## プロジェクト構成

```
advanced/
├── .env-local              # 環境変数テンプレート
├── README.md               # 原文 README
├── all_networks.py         # EVM / SVM / TVM スキーム登録
├── pyproject.toml          # 依存関係定義
├── index.py                # CLI エントリポイント
├── hooks.py                # ライフサイクルフックのサンプル
├── preferred_network.py    # カスタムセレクターのサンプル
├── builder_pattern.py      # ネットワーク別登録のサンプル
└── spend_controls.py       # 支出制御のサンプル
```

## ベストプラクティス

1. **可観測性のためにフックを活用する** - デバッグやメトリクス収集のため決済イベントを記録
2. **ネットワーク優先度を設定する** - ユーザーが好みのネットワークを優先できるようにする
3. **環境ごとに鍵を分離する** - テストに本番用の秘密鍵を使わない

### Cardano

`all_networks.py` は Cardano Preprod にも対応しています。`uv sync` で依存関係をインストールした後、`CARDANO_NETWORK=cardano:preprod` を設定してください。クライアントでは `CARDANO_MNEMONIC` と `BLOCKFROST_PROJECT_ID`、サーバーでは `CARDANO_ADDRESS`、ファシリテーターでは `BLOCKFROST_PROJECT_ID` のみを使用します。`FACILITATOR_URL` には Cardano 対応ファシリテーターを指定してください。デフォルトの USD 価格は Preprod USDM を使用するため、購入側には USDM と手数料・最小 UTxO デポジット用の ADA が必要です。

`CARDANO_RPC_URL` は Preprod Blockfrost URL を上書きします。別のネットワークを選択する場合は、対応するプロバイダー URL とプロジェクト ID を指定してください。明示的な ADA 価格、スクリプト決済、Masumi 見積もり、確認ポリシーの詳細は [Cardano メカニズムガイド](../../../../python/x402/mechanisms/cardano/README.md) を参照してください。
