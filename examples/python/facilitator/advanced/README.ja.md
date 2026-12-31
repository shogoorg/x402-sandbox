# x402 Advanced ファシリテーターサンプル（Python）

EVM・SVM・TVM にまたがる全ネットワーク対応、Bazaar ディスカバリ、ライフサイクルフックなどの高度な x402 パターンを示す FastAPI ファシリテーターサービスです。

## 前提条件

- Python 3.10+
- uv（[docs.astral.sh/uv](https://docs.astral.sh/uv/getting-started/installation/) からインストール）
- 任意の決済署名者セット：
  - トランザクション手数料用の Base Sepolia ETH を保有する EVM 秘密鍵
  - トランザクション手数料用の Solana Devnet SOL を保有する SVM 秘密鍵
  - TON テストネット残高のある TVM 秘密鍵

TVM ファシリテーターウォレットに資金を入れるには、[@testgiver_ton_bot](https://t.me/testgiver_ton_bot) からテストネット TON を取得してください。ファシリテーターウォレットはリレー手数料分の TON のみ必要で、テスト実行前に**最低 1.1 TON** を保有している必要があります。

> **注意:** ファシリテーターは `highload-wallet-v3` アカウントを使用するため、ファシリテーターのウォレットアドレスは W5 アドレスとは異なります。同じ鍵から導出される W5 アドレスではなく、`highload-v3` アドレスへ入金してください。

支払元ウォレット用のテストネット USDT を取得するには、[テストネット USDT 送金リンク](https://app.tonkeeper.com/transfer/kQDNUDJC0iQvJoZp0ml-YteL1NtTXKphU03CTI5v4VtBhGYs?amount=49000000&bin=te6cckEBAQEAFgAAKClXdJkAAAAAAAAAAAAAAAAAmJaAhDUekg) を開くか、以下の QR コードをスキャンしてください：
<img width="228" height="228" alt="QR code for the testnet USDT transfer link" src="https://github.com/user-attachments/assets/da09ad03-388d-4960-88bf-afbacf4a7c65" />

## セットアップ

1. `.env-local` を `.env` にコピーします：

```bash
cp .env-local .env
```

2. 必要な環境変数を設定します：

- `EVM_PRIVATE_KEY` - Ethereum 秘密鍵
- `SVM_PRIVATE_KEY` - Solana 秘密鍵
- `TVM_PRIVATE_KEY` - ファシリテーターウォレット用の TVM 秘密鍵
- `TVM_NETWORK` - TVM CAIP-2 ネットワーク（任意、デフォルト: `tvm:-3`）
- `TONCENTER_API_KEY` - TVM テストネット用 Toncenter API キー（任意）
- `TONCENTER_BASE_URL` - カスタム Toncenter ベース URL（任意）
- `PORT` - サーバーポート（任意、デフォルト: 4022）

3. 依存関係をインストールします：

```bash
uv sync --reinstall-package x402
```

4. サーバーを起動します：

```bash
uv run python all_networks.py   # All supported networks with optional chain configuration
uv run python bazaar.py         # Bazaar discovery extension
```

## 利用可能なサンプル

| サンプル | コマンド | 説明 |
| -------- | -------- | ---- |
| `all_networks` | `uv run python all_networks.py` | オプションのチェーン設定付きで全対応ネットワークをサポート |
| `bazaar` | `uv run python bazaar.py` | x402 リソースをカタログ化するための Bazaar ディスカバリ拡張 |

## API エンドポイント

### GET /supported

対応するネットワークとスキームを返します。

### POST /verify

支払い署名を検証します。

### POST /settle

検証済みの支払いをオンチェーンへブロードキャストして精算します。

## ネットワーク識別子

ネットワークには [CAIP-2](https://github.com/ChainAgnostic/CAIPs/blob/main/CAIPs/caip-2.md) 形式を使用します：

- `eip155:84532` — Base Sepolia
- `eip155:8453` — Base Mainnet
- `solana:EtWTRABZaYq6iMfeYKouRu166VU2xqa1` — Solana Devnet
- `solana:5eykt4UsFv8P8NJdTREpY1vzqKqZKvdp` — Solana Mainnet
- `tvm:-3` — TON Testnet
- `tvm:-239` — TON Mainnet

### Cardano

`all_networks.py` は Cardano Preprod にも対応しています。`uv sync` で依存関係をインストールした後、`CARDANO_NETWORK=cardano:preprod` を設定してください。クライアントでは `CARDANO_MNEMONIC` と `BLOCKFROST_PROJECT_ID`、サーバーでは `CARDANO_ADDRESS`、ファシリテーターでは `BLOCKFROST_PROJECT_ID` のみを使用します。`FACILITATOR_URL` には Cardano 対応ファシリテーターを指定してください。デフォルトの USD 価格は Preprod USDM を使用するため、購入側には USDM と手数料・最小 UTxO デポジット用の ADA が必要です。

`CARDANO_RPC_URL` は Preprod Blockfrost URL を上書きします。別のネットワークを選択する場合は、対応するプロバイダー URL とプロジェクト ID を指定してください。明示的な ADA 価格、スクリプト決済、Masumi 見積もり、確認ポリシーの詳細は [Cardano メカニズムガイド](../../../../python/x402/mechanisms/cardano/README.md) を参照してください。

Cardano の検証と精算は HTTP イベントループの応答性を保つためワーカースレッドで実行されます。サンプルのフックは決済処理と同じワーカーイベントループ内で実行されるため、フック内で非同期クライアントを使用する場合はワーカーのライフサイクル内で生成し、HTTP イベントループに紐づいたクライアントを共有しないでください。
