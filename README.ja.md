# x402

[![Slack Community](https://img.shields.io/badge/Slack-Join%20Community-4A154B?logo=slack&logoColor=white)](http://slack.x402.org/)

x402 は、インターネットネイティブな決済のためのオープン標準です。暗号資産・法定通貨を問わずあらゆるネットワーク、およびステーブルコイン・トークン・法定通貨などのあらゆる価値形態のサポートを目指しています。

```typescript
app.use(
  paymentMiddleware(
    {
      "GET /weather": {
        accepts: [...],                 // As many networks / schemes as you want to support
        description: "Weather data",    // what your endpoint does
      },
    },
  ),
);
// That's it! See examples/ for full details
```

## インストール

<details>
<summary><b>Typescript</b></summary>

<br/>

> チェーンごとの x402 実装、コードサンプル、統合ガイドなど、利用可能な全パッケージは [**Typescript SDK**](./typescript/) を参照してください。

```shell
# All available reference sdks
npm install @x402/core \
  @x402/evm @x402/base @x402/svm @x402/avm @x402/aptos @x402/casper @x402/stellar @x402/tvm @x402/hedera @x402/keeta @x402/canton \
  @x402/axios @x402/fastify @x402/fetch @x402/express @x402/hono @x402/next @x402/paywall @x402/extensions @x402/mcp
```

```shell
# Minimal Fetch client
npm install @x402/core @x402/evm @x402/svm @x402/fetch
```

```shell
# Minimal express Server
npm install @x402/core @x402/evm @x402/svm @x402/express
```

</details>

<details>
<summary><b>Python</b></summary>

<br/>

> コードサンプルと統合ガイドは [**`python/x402`**](./python/) フォルダを参照してください。

```shell
pip install x402
```

</details>

<details>
<summary><b>Go</b></summary>

<br/>

> コードサンプルと統合ガイドは [**`go/`**](./go/) フォルダを参照してください。

```shell
go get github.com/x402-foundation/x402/go/v2
```

</details>


## 基本原則（Principles）

- **オープン標準（Open standard）:** x402 は誰でも自由にアクセス・利用できるオープンな標準仕様であり、特定の事業者への依存を強制しません。
- **HTTP / トランスポートネイティブ（HTTP / Transport Native）:** x402 は既存のデータ転送をシームレスに補完するよう設計されており、可能な限り通常のクライアント／サーバー間のフロー外での追加リクエストを要求しません。
- **ネットワーク・トークン・通貨非依存（Network, token, and currency agnostic）:** [CONTRIBUTING.md](https://github.com/x402-foundation/x402/blob/main/CONTRIBUTING.md) の受け入れ基準を満たす限り、新しいネットワーク（暗号資産・法定通貨）、署名標準、スキームの追加コントリビューションを歓迎します。法定通貨ネットワークへ拡張されることもありますが、法定通貨のためにオンチェーン決済の優先度を下げることはありません。
- **後方互換性（Backwards Compatible）:** 標準のセキュリティ上やむを得ない場合を除き、既存ネットワークのサポートを廃止しません。可能な限り、マイナーバージョン変更では後方互換性を維持します。
- **トラスト最小化（Trust minimizing）:** すべての決済スキームにおいて、ファシリテーターやリソースサーバーがクライアントの意図（署名）に反して資金を動かすことは一切できない設計にします。
- **使いやすさ（Easy to use）:** x402 コミュニティは、他のインターネット決済手段に比べて使いやすさを高めることを目指しています。暗号資産固有の複雑な処理は可能な限りクライアントとリソースサーバーから抽象化してファシリテーターへ集約するため、クライアント／サーバー側はガス代や RPC などを意識する必要がありません。

## エコシステム

**コミュニティ:** 質問・議論・制作物の共有は [x402 Slack](http://slack.x402.org/) にご参加ください。

厳選されたサードパーティ SDK・拡張機能・ファシリテーターは [Developer Tools ドキュメント](https://docs.x402.org/dev-tools/overview) に掲載されています。より幅広い x402 サービスや連携先を探すには、[x402scan.com](https://x402scan.com)、[Agentic.Market](https://agentic.market)、[Pay.sh](https://pay.sh)、[app.ampersend.ai/discover](https://app.ampersend.ai/discover)、[x402-list.com](https://x402-list.com) などのコミュニティディレクトリも参照してください。

**ドキュメント:** 公開ドキュメントのソース（Mintlify）は [`docs/`](./docs/) にあります。決済**スキーム**には **`exact`**、**`upto`**、**`batch-settlement`** があり、仕様書は [`specs/schemes/`](./specs/schemes/) に配置されています。

## 本番運用の構成選択

テストネット開発やクイックスタートでは、公開 x402 ファシリテーターを使うのが最も手軽です。本番メインネットのルートでは、以下のいずれかのファシリテーター構成を明示的に選択してください：

- 対象ネットワークに対応した本番向けファシリテータープロバイダーを利用する
- 自前のファシリテーターを運用する
- リソースサーバー内部で [セルフファシリテーション](./examples/typescript/servers/self-facilitation/README.md) を行う

メインネットの EVM ルートにおいて、公開 `x402.org` ファシリテーターを本番のデフォルトとみなさないでください。運用ガイドラインは [Facilitator ドキュメント](https://docs.x402.org/core-concepts/facilitator)、[Facilitators ディレクトリ](https://docs.x402.org/dev-tools/facilitators)、および [Networks & Token Support](https://docs.x402.org/core-concepts/network-and-token-support) を参照してください。

## 用語定義

- `resource`: インターネット上の対象リソース（Web ページ、ファイルサーバー、RPC サービス、API など、HTTP / HTTPS リクエストを受け付けるもの全般）。
- `client`: リソースに対して支払いを行おうとする主体。
- `facilitator`: 1 つまたは複数のネットワークにおける支払いの検証および実行（精算）を仲介・代行するサーバー。
- `resource server`: クライアントに API やその他のリソースを提供する HTTP サーバー。

## 技術目標

- クライアント・サーバー・ファシリテーターすべてにとってパーミッションレスかつ安全であること
- クライアント・リソースサーバー双方の導入ハードルを最小限にすること
- 最小限の組み込みコード（サーバー側 1 行、クライアント側 1 関数）
- レスポンス速度と支払い保証のトレードオフを選択できること
- さまざまな決済フローやネットワークへ拡張可能であること

## 仕様（Specification）

x402 標準の完全な仕様書は `specs/` を参照してください。

### 典型的な x402 フロー

x402 決済は通常以下のフローに従いますが、サーバー側には高い柔軟性があります（詳細は `examples/` 内の `advanced` フォルダを参照）。
![](./static/flow.png)

以下は `x402` プロトコルによる決済フローの概要です。なお、クライアントが対象リソースの支払い条件を事前に知っている場合、ステップ (1) と (2) は省略できます。

1. `Client` が `resource server` に HTTP リクエストを送信します。

2. `Resource server` はステータス `402 Payment Required` と、Base64 エンコードされた `PaymentRequired` オブジェクトを `PAYMENT-REQUIRED` ヘッダーに含めて返します。

3. `Client` はサーバーレスポンスで提示された `PaymentRequirements` の中から 1 つを選択し、その `scheme` と `network` に基づいて `PaymentPayload` を作成します。

4. `Client` は `PaymentPayload` を `PAYMENT-SIGNATURE` ヘッダーに含めて、HTTP リクエストをリソースサーバーへ再送します。

5. `Resource server` はローカル検証、または `facilitator` の `/verify` エンドポイントへ `PaymentPayload` と `PaymentRequirements` を POST することで、支払いの有効性を検証します。

6. `Facilitator` は `PaymentPayload` の `scheme` と `network` に基づいて検証を実行し、`Verification Response` を返します。

7. 検証が有効であれば、リソースサーバーはリクエストされた処理を実行します。無効であれば、`402 Payment Required` ステータスと `Payment Required Response` JSON をレスポンスボディで返します。

8. `Resource server` は直接ブロックチェーンと通信するか、`facilitator server` の `/settle` エンドポイントへ `PaymentPayload` と `PaymentRequirements` を POST して支払いを精算します。

9. `Facilitator server` は `PaymentPayload` の `scheme` と `network` に基づいてブロックチェーンへ支払いトランザクションを送信します。

10. `Facilitator server` はブロックチェーン上で支払いが確定するのを待ちます。

11. `Facilitator server` は `Payment Execution Response` をリソースサーバーへ返します。

12. `Resource server` は `Client` へ `200 OK` レスポンスとして要求されたリソースをボディで返し、精算成功時には `Settlement Response` を Base64 エンコードした JSON として `PAYMENT-RESPONSE` ヘッダーに含めます。

### スキーム（Schemes）

スキームとは、資金を移動させるための論理的な仕組みのことです。

ブロックチェーンでは資金移動の多様な方式が可能なため、`x402` プロトコルは `scheme` フィールドによってさまざまな精算方式へ拡張できるようになっています。

各決済スキームは、支払いを完了させるために必要な操作に応じて異なる振る舞いを持ちます。
たとえば **`exact`** は指定金額ちょうどを送金します（例: 記事 1 本を読むために $1 支払う）。**`upto`** は 1 リクエストあたりの上限額までを承認し、売り手は上限内で実際の利用分だけを精算します。**`batch-settlement`**（EVM）はエスクローとオフチェーンバウチャーを使用し、HTTP リクエストごとに毎回オンチェーン精算する代わりに、多数の少額課金をまとめてオンチェーンで引き出せるようにします。

各スキームの詳細仕様は `specs/schemes` を参照してください。EVM チェーン上の **exact** 決済は `specs/schemes/exact/scheme_exact_evm.md` に記載されています。

### スキームとネットワークの違い（Schemes vs Networks）

スキームは資金移動の論理的な方式であるため、同じスキームでもブロックチェーンごとに実装方法は異なります（例: Ethereum 上での `exact` の実装は、Solana 上での実装とは大きく異なります）。

そのため、クライアントとファシリテーターは適切なペイロード作成および検証・精算を行うために、対応する `(scheme, network)` のペアを明示的にサポートする必要があります。
