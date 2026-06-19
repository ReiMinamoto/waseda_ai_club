# ニュース検索 MCP 実装メモ

Momonga Search API を使って、「ニュースを調べる」MCP を実装するためのメモ。

## 作るもの

必須 MCP:

- `search_news`

`search_news` だけ作る。新着一覧用の MCP は作らない。

## 前提

Momonga Search API の `news` は、記事本文ではなく「根拠参照先付きのニュース statement」を返す。

MCP は、取得した `statement` と `references[]` を LLM が使いやすい形で返す。記事本文を取りに行く実装は不要。

## 環境変数

`.env` を読み込んで、次の環境変数を使う。

- `MOMONGA_SEARCH_API_KEY`
- `MOMONGA_BASE_URL`

`MOMONGA_BASE_URL` が未設定なら、既定値は次でよい。

```text
https://api.momongasearch.com/v1
```

実装側では dotenv などで `.env` を読み込めばよい。

## `search_news`

自然文クエリで news statement を検索する MCP。

呼ぶ API:

```text
POST /v1/search/news
```

入力:

- `query`: 必須。探したいニュースやイベント。
- `security_codes`: 任意。証券コードの配列。
- `timeline_since`: 任意。JST の `YYYY-MM-DD`。
- `timeline_until`: 任意。JST の `YYYY-MM-DD`。
- `match_type`: 任意。`semantic` または `lexical`。未指定なら `semantic`。
- `top_k`: 任意。未指定なら 10 件程度。

使い分け:

- 通常は `match_type: "semantic"` を使う。
- 「日銀 利上げ」のような短いキーワード検索だけ `match_type: "lexical"` にする。

リクエスト例:

```json
{
  "query": "日本の長期金利上昇に関するニュース",
  "match_type": "semantic",
  "top_k": 10
}
```

銘柄で絞る例:

```json
{
  "query": "原油価格の上昇に関するニュース",
  "security_codes": ["8058"],
  "match_type": "semantic",
  "top_k": 10
}
```

## 実装でやらないこと

- 記事本文を取得しようとしない。
- documents API を呼ばない。
- `GET /v1/news` を実装しない。
- `POST /v1/search/documents` を実装しない。
- `/content`、`/toc`、ページ画像、元ファイル取得を実装しない。
- news の `references[]` と documents の `reference_url` を混同しない。
- 検索結果と新着一覧を混ぜて独自ランキングしない。

## 最低限の実装チェック

- `MOMONGA_SEARCH_API_KEY` を環境変数から読む。
- `search_news` は `POST /v1/search/news` を呼ぶ。
- `match_type` の既定値は `semantic`。
- `top_k` は未指定なら 10 件程度。
- MCP の戻り値が長くなりすぎないように、返却件数と項目を絞る。

## プラスアルファ

このAPIにはまだまだ機能があるので、もっと実装したい場合は以下のサイトに詳細な仕様があるので実装してみましょう！ https://momongasearch.com/docs
