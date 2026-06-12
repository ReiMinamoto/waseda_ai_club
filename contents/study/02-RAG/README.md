# 02-RAG: AI研 HP 検索デモ

## ファイル

| ファイル | 説明 |
|---|---|
| `waseda_ai_club.jsonl` | 検索対象のドキュメント |
| `waseda_ai_club_search.py` | 検索スクリプト |

## 必要なもの

- Python 3.13 以上
- [uv](https://docs.astral.sh/uv/)（仮想環境の作成・依存管理に使う）

仮想環境を自分で作る必要はありません。`uv` が自動で `.venv` を用意します。

## セットアップ

### リポジトリを clone する場合（おすすめ）

```bash
git clone https://github.com/ReiMinamoto/waseda_ai_club.git
cd waseda_ai_club
uv sync
```

### このフォルダの 2 ファイルだけ使う場合

`waseda_ai_club.jsonl` と `waseda_ai_club_search.py` を同じフォルダに置き、そこで一度だけセットアップします。

```bash
cd /path/to/02-RAG
uv venv
uv pip install numpy scikit-learn sentence-transformers transformers
```

## 実行方法

リポジトリルートから:

```bash
uv run python contents/study/02-RAG/waseda_ai_club_search.py "春学期の開発会" \
  --path contents/study/02-RAG/waseda_ai_club.jsonl
```

2 ファイルだけのフォルダから（セットアップ済みの場合）:

```bash
uv run python waseda_ai_club_search.py "春学期の開発会"
```

```bash
# キーワード検索（デフォルト・追加ダウンロードなし）
uv run python waseda_ai_club_search.py "春学期の開発会"

# ベクトル検索（初回は embedding モデルのダウンロードあり）
uv run python waseda_ai_club_search.py "LLM入門" --method vector

# ハイブリッド検索
uv run python waseda_ai_club_search.py "起業" --method hybrid

# 件数を変える
uv run python waseda_ai_club_search.py "勉強会" --top-k 3
```

### オプション

| オプション | 説明 | デフォルト |
|---|---|---|
| `query` | 検索クエリ（必須） | — |
| `--path` | JSONL ファイルのパス | `waseda_ai_club.jsonl` |
| `--method` | `keyword` / `vector` / `hybrid` | `keyword` |
| `--top-k` | 返す件数 | `5` |

## すでに仮想環境がある場合

venv を自分で管理している場合は、従来どおり `python` でも動きます。

```bash
pip install numpy scikit-learn sentence-transformers transformers
python waseda_ai_club_search.py "LLM入門" --method vector
```

## 検索方式の違い

- **keyword**: 文字 n-gram の TF-IDF。形態素解析なしで日本語も扱える
- **vector**: sentence-transformers による意味検索
- **hybrid**: keyword と vector のスコアを組み合わせる
