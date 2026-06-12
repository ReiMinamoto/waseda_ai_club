from __future__ import annotations

import argparse
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np
from sentence_transformers import SentenceTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

SearchMethod = Literal["keyword", "vector", "hybrid"]


@dataclass
class Document:
    id: str
    section: str
    title: str
    content: str
    url: str | None = None
    date: str | None = None
    type: str | None = None

    @property
    def search_text(self) -> str:
        # タイトル・セクションも検索対象に入れるのが重要。
        # contentだけだとイベント名やカテゴリ名を拾いにくい。
        parts = [self.title, self.section, self.content]
        if self.date:
            parts.append(self.date)
        if self.type:
            parts.append(self.type)
        return "\n".join(p for p in parts if p)


class AiKenSearch:
    """AI研HPデータ用の小さな検索クラス。

    - keyword: 文字n-gram TF-IDF。日本語でも形態素解析なしで動く。
    - vector: sentence-transformers による意味検索。
    - hybrid: keyword と vector を正規化して足す。
    """

    def __init__(
        self,
        jsonl_path: str | Path,
        embedding_model: str = "cl-nagoya/ruri-v3-30m",
        hybrid_alpha: float = 0.55,
    ) -> None:
        self.jsonl_path = Path(jsonl_path)
        self.embedding_model_name = embedding_model
        self.hybrid_alpha = hybrid_alpha  # vector の重み。0.55なら少し意味検索寄り。

        self.docs = self._load_jsonl(self.jsonl_path)
        if not self.docs:
            raise ValueError(f"No documents found: {self.jsonl_path}")

        self.texts = [doc.search_text for doc in self.docs]

        # 日本語キーワード検索は単語分割が面倒なので、文字n-gramにする。
        # 固有名詞・イベント名・ツール名に強い。
        self.keyword_vectorizer = TfidfVectorizer(
            analyzer="char",
            ngram_range=(2, 5),
            lowercase=True,
            min_df=1,
        )
        self.keyword_matrix = self.keyword_vectorizer.fit_transform(self.texts)

        self.embedding_model = None
        self.doc_embeddings = None

    @staticmethod
    def _load_jsonl(path: Path) -> list[Document]:
        docs: list[Document] = []
        with path.open("r", encoding="utf-8") as f:
            for line_no, line in enumerate(f, start=1):
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError as e:
                    raise ValueError(f"Invalid JSON at line {line_no}: {e}") from e

                docs.append(
                    Document(
                        id=str(obj.get("id", f"doc_{line_no}")),
                        section=str(obj.get("section", "")),
                        title=str(obj.get("title", "")),
                        content=str(obj.get("content", "")),
                        url=obj.get("url"),
                        date=obj.get("date"),
                        type=obj.get("type"),
                    )
                )
        return docs

    def _ensure_vector_index(self) -> None:
        if self.doc_embeddings is not None:
            return

        self.embedding_model = SentenceTransformer(self.embedding_model_name)

        # Ruri v3 は retrieval 用に 検索文書/検索クエリ prefix を付ける。
        passages = [f"検索文書: {text}" for text in self.texts]
        self.doc_embeddings = self.embedding_model.encode(
            passages,
            normalize_embeddings=True,
            show_progress_bar=False,
        )

    def keyword_scores(self, query: str) -> np.ndarray:
        q = self.keyword_vectorizer.transform([query])
        return cosine_similarity(q, self.keyword_matrix).ravel()

    def vector_scores(self, query: str) -> np.ndarray:
        self._ensure_vector_index()
        assert self.embedding_model is not None
        assert self.doc_embeddings is not None
        q_emb = self.embedding_model.encode(
            [f"検索クエリ: {query}"],
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        # normalize済みなので内積=cos類似度
        return np.dot(self.doc_embeddings, q_emb[0])

    @staticmethod
    def _minmax(x: np.ndarray) -> np.ndarray:
        x = np.asarray(x, dtype=float)
        mn, mx = float(x.min()), float(x.max())
        if math.isclose(mx, mn):
            return np.zeros_like(x)
        return (x - mn) / (mx - mn)

    def search_ai_ken_docs(
        self,
        query: str,
        method: SearchMethod = "keyword",
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        """AI研ドキュメントを検索する。

        Args:
            query: 検索クエリ
            method: keyword / vector / hybrid
            top_k: 返す件数

        Returns:
            doc_id, title, section, score, content などを含む辞書のリスト。
        """
        if not query.strip():
            raise ValueError("query is empty")
        if method not in {"keyword", "vector", "hybrid"}:
            raise ValueError("method must be keyword, vector, or hybrid")
        if top_k <= 0:
            raise ValueError("top_k must be positive")

        k_scores = self.keyword_scores(query)

        if method == "keyword":
            scores = k_scores
            vector_scores = np.zeros_like(k_scores)
        else:
            v_scores = self.vector_scores(query)
            vector_scores = v_scores
            if method == "vector":
                scores = v_scores
            else:
                keyword_scores_norm = self._minmax(k_scores)
                vector_scores_norm = self._minmax(v_scores)
                scores = (
                    self.hybrid_alpha * vector_scores_norm
                    + (1 - self.hybrid_alpha) * keyword_scores_norm
                )

        top_indices = np.argsort(scores)[::-1][:top_k]
        results: list[dict[str, Any]] = []
        for rank, idx in enumerate(top_indices, start=1):
            doc = self.docs[int(idx)]
            results.append(
                {
                    "rank": rank,
                    "doc_id": doc.id,
                    "section": doc.section,
                    "title": doc.title,
                    "score": round(float(scores[idx]), 4),
                    "keyword_score": round(float(k_scores[idx]), 4),
                    "vector_score": round(float(vector_scores[idx]), 4),
                    "content": self._shorten(doc.content),
                    "url": doc.url,
                    "date": doc.date,
                    "type": doc.type,
                }
            )
        return results

    def get_ai_ken_doc(self, doc_id: str) -> dict[str, Any]:
        """doc_idから本文を取得する。MCP toolにするなら検索と分けると使いやすい。"""
        for doc in self.docs:
            if doc.id == doc_id:
                return {
                    "doc_id": doc.id,
                    "section": doc.section,
                    "title": doc.title,
                    "content": doc.content,
                    "url": doc.url,
                    "date": doc.date,
                    "type": doc.type,
                }
        raise KeyError(f"doc_id not found: {doc_id}")

    @staticmethod
    def _shorten(text: str, max_chars: int = 180) -> str:
        text = re.sub(r"\s+", " ", text).strip()
        if len(text) <= max_chars:
            return text
        return text[:max_chars] + "..."


def print_results(results: list[dict[str, Any]]) -> None:
    for r in results:
        print(f"[{r['rank']}] {r['title']}  ({r['section']})")
        print(
            f"    score={r['score']}  keyword={r['keyword_score']}  vector={r['vector_score']}  id={r['doc_id']}"
        )
        print(f"    {r['content']}")
        print()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("query", help="検索クエリ")
    parser.add_argument(
        "--path", default="waseda_ai_club.jsonl", help="JSONLファイルパス"
    )
    parser.add_argument(
        "--method", choices=["keyword", "vector", "hybrid"], default="keyword"
    )
    parser.add_argument("--top-k", type=int, default=5)
    args = parser.parse_args()

    searcher = AiKenSearch(args.path)
    results = searcher.search_ai_ken_docs(
        args.query,
        method=args.method,
        top_k=args.top_k,
    )
    print_results(results)


if __name__ == "__main__":
    main()
