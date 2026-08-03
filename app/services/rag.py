from __future__ import annotations

import hashlib
import json
import math
import re
from datetime import UTC, datetime
from typing import Any

from app.db import Database

TOKEN_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9.\-]{1,}")


def local_embedding(text: str, dimensions: int = 384) -> list[float]:
    """Build a deterministic, dependency-light semantic-ish fallback vector.

    The production path uses OpenAI embeddings. This fallback keeps search and
    tests functional without sending data to a third party or requiring a key.
    """
    vector = [0.0] * dimensions
    tokens = [token.lower() for token in TOKEN_PATTERN.findall(text)]
    for index, token in enumerate(tokens):
        digest = hashlib.blake2b(token.encode(), digest_size=8).digest()
        slot = int.from_bytes(digest[:4], "big") % dimensions
        sign = -1.0 if digest[4] & 1 else 1.0
        vector[slot] += sign * (1.0 + min(len(token), 12) / 24)
        if index and index < len(tokens):
            bigram = f"{tokens[index - 1]}::{token}"
            bigram_digest = hashlib.blake2b(bigram.encode(), digest_size=8).digest()
            vector[int.from_bytes(bigram_digest[:4], "big") % dimensions] += 0.55
    norm = math.sqrt(sum(value * value for value in vector)) or 1.0
    return [value / norm for value in vector]


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if len(left) != len(right) or not left:
        return 0.0
    return sum(a * b for a, b in zip(left, right, strict=True))


class RagService:
    def __init__(
        self,
        database: Database,
        openai_api_key: str | None,
        model: str,
        embedding_model: str,
    ):
        self.database = database
        self.openai_api_key = openai_api_key
        self.model = model
        self.embedding_model = embedding_model
        self._client: Any | None = None

    @property
    def client(self) -> Any | None:
        if not self.openai_api_key:
            return None
        if self._client is None:
            from openai import OpenAI

            self._client = OpenAI(api_key=self.openai_api_key)
        return self._client

    def embed(self, text: str) -> tuple[list[float], str]:
        if self.client is not None:
            response = self.client.embeddings.create(
                input=text[:20_000], model=self.embedding_model
            )
            return list(response.data[0].embedding), self.embedding_model
        return local_embedding(text), "northstar-local-hash-v1"

    def upsert_documents(self, documents: list[dict[str, object]]) -> int:
        indexed = 0
        for document in documents:
            document_id = str(
                document.get("id") or hashlib.sha256(str(document).encode()).hexdigest()[:20]
            )
            title = str(document.get("title", "Untitled"))
            content = str(document.get("summary") or document.get("content") or title)
            embedding, model = self.embed(f"{title}\n{content}")
            tickers = ",".join(str(value) for value in document.get("tickers", []))
            self.database.execute(
                """
                INSERT INTO rag_documents
                    (id, title, content, source, url, tickers, published_at, embedding, embedding_model, indexed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    title = excluded.title,
                    content = excluded.content,
                    source = excluded.source,
                    url = excluded.url,
                    tickers = excluded.tickers,
                    published_at = excluded.published_at,
                    embedding = excluded.embedding,
                    embedding_model = excluded.embedding_model,
                    indexed_at = excluded.indexed_at
                """,
                (
                    document_id,
                    title,
                    content,
                    str(document.get("source", "Unknown")),
                    str(document.get("url", "")),
                    tickers,
                    str(document.get("published_at", "")),
                    json.dumps(embedding),
                    model,
                    datetime.now(UTC).isoformat(),
                ),
            )
            indexed += 1
        return indexed

    def search(self, query: str, top_k: int = 6) -> list[dict[str, object]]:
        query_vector, query_model = self.embed(query)
        rows = self.database.fetch_all(
            """
            SELECT id, title, content, source, url, tickers, published_at, embedding, embedding_model
            FROM rag_documents
            WHERE embedding IS NOT NULL
            ORDER BY published_at DESC
            LIMIT 250
            """
        )
        scored: list[dict[str, object]] = []
        for row in rows:
            try:
                vector = json.loads(str(row["embedding"]))
            except json.JSONDecodeError:
                continue
            if str(row["embedding_model"]) != query_model:
                # Embeddings from unlike spaces are not comparable. Re-embed the
                # small stored corpus on demand using the active provider.
                vector, _ = self.embed(f"{row['title']}\n{row['content']}")
            score = cosine_similarity(query_vector, vector)
            scored.append(
                {
                    "id": str(row["id"]),
                    "title": str(row["title"]),
                    "content": str(row["content"]),
                    "source": str(row["source"]),
                    "url": str(row["url"] or ""),
                    "tickers": [value for value in str(row["tickers"]).split(",") if value],
                    "published_at": str(row["published_at"] or ""),
                    "score": round(score, 4),
                }
            )
        return sorted(scored, key=lambda item: float(item["score"]), reverse=True)[:top_k]

    def answer(
        self,
        question: str,
        mode: str,
        context: dict[str, object],
        top_k: int = 6,
    ) -> dict[str, object]:
        sources = self.search(question, top_k=top_k)
        if not sources:
            return {
                "answer": "No indexed evidence is available yet. Refresh the research index after market news loads, then ask again.",
                "sources": [],
                "mode": mode,
                "model": "none",
                "disclaimer": "Research workflow only; not individualized investment advice.",
            }

        evidence = "\n\n".join(
            f"[{source['id']}] {source['title']} — {source['source']} ({source['published_at']})\n{source['content']}\nURL: {source['url']}"
            for source in sources
        )
        portfolio = context.get("portfolio", {})
        leaders = context.get("leaders", [])
        instructions = (
            "You are Northstar, a rigorous public-markets research assistant. "
            "Use only the supplied evidence and portfolio snapshot. Separate facts, inference, and unknowns. "
            "Cite factual claims inline using the exact bracketed source IDs. Never invent prices, returns, news, "
            "or citations. Do not promise outperformance and do not frame a screen result as a trade recommendation. "
            "For allocation mode, produce a paper-allocation research plan with guardrails, a cash option, maximum "
            "position weights, thesis checks, and reasons to do nothing; never claim to execute a trade. "
            "Lead with the decision-relevant conclusion, then evidence, risks, and next checks."
        )
        user_input = (
            f"MODE: {mode}\nQUESTION: {question}\n\n"
            f"PORTFOLIO SNAPSHOT:\n{json.dumps(portfolio, default=str)[:8_000]}\n\n"
            f"DIVERSIFIED LEADERS:\n{json.dumps(leaders, default=str)[:5_000]}\n\n"
            f"RETRIEVED EVIDENCE:\n{evidence}"
        )
        if self.client is not None:
            response = self.client.responses.create(
                model=self.model,
                instructions=instructions,
                input=user_input,
            )
            answer = response.output_text
            model = self.model
        else:
            answer = self._offline_brief(question, mode, portfolio, leaders, sources)
            model = "northstar-offline-research-brief"
        return {
            "answer": answer,
            "sources": sources,
            "mode": mode,
            "model": model,
            "disclaimer": "Educational research and paper-allocation support only; not individualized investment advice or trade execution.",
        }

    @staticmethod
    def _offline_brief(
        question: str,
        mode: str,
        portfolio: object,
        leaders: object,
        sources: list[dict[str, object]],
    ) -> str:
        citations = " ".join(f"[{source['id']}]" for source in sources[:3])
        lead_names = (
            ", ".join(str(row.get("ticker")) for row in leaders[:5])
            if isinstance(leaders, list)
            else "the current screen"
        )
        if mode == "weekly_allocation":
            return (
                f"**Paper-allocation research plan**\n\nThe current diversified screen highlights {lead_names}, but recent performance alone is not a sufficient buy signal. {citations}\n\n"
                "1. Keep the weekly contribution in cash until each candidate passes a thesis, valuation, concentration, and downside check.\n"
                "2. If testing an idea in the paper tracker, cap any new name at 20% of that week's contribution and avoid adding to an already concentrated exposure.\n"
                "3. Recheck the evidence after earnings or any material news; define the fact that would invalidate the candidate before allocating.\n\n"
                "**Why doing nothing can be correct:** the research index does not contain complete valuation, filing, liquidity, tax, or personal-suitability inputs."
            )
        return (
            f"**Research brief**\n\nFor “{question},” the strongest retrieved evidence is concentrated in the cited items below. {citations}\n\n"
            f"The screen currently highlights {lead_names}. Treat these as research candidates—not recommendations—because short-horizon momentum does not establish valuation support, earnings durability, or an investable entry.\n\n"
            "**Next checks:** verify the latest company filing, earnings guidance, valuation versus history and peers, liquidity, portfolio overlap, and the specific event that would disconfirm the thesis."
        )
