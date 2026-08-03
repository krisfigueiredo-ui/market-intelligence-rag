from __future__ import annotations

import pytest

from app.db import Database
from app.services.rag import RagService, cosine_similarity, local_embedding


def make_rag(tmp_path) -> RagService:
    database = Database(tmp_path / "rag.db")
    database.initialize()
    return RagService(
        database, openai_api_key=None, model="gpt-5.6", embedding_model="text-embedding-3-small"
    )


def test_local_embedding_is_deterministic_and_normalized() -> None:
    first = local_embedding("NVIDIA data center demand")
    second = local_embedding("NVIDIA data center demand")
    assert first == second
    assert sum(value * value for value in first) ** 0.5 == pytest.approx(1)


def test_cosine_similarity() -> None:
    assert cosine_similarity([1, 0], [1, 0]) == 1
    assert cosine_similarity([1, 0], [0, 1]) == 0
    assert cosine_similarity([], []) == 0


def test_rag_retrieves_relevant_document(tmp_path) -> None:
    rag = make_rag(tmp_path)
    rag.upsert_documents(
        [
            {
                "id": "ai",
                "title": "NVIDIA data center demand",
                "summary": "AI infrastructure orders and accelerator revenue remain in focus.",
                "source": "Test",
                "url": "https://example.com/ai",
                "tickers": ["NVDA"],
                "published_at": "2026-08-01T12:00:00Z",
            },
            {
                "id": "oil",
                "title": "Oil market update",
                "summary": "Crude inventories and refinery utilization changed.",
                "source": "Test",
                "url": "https://example.com/oil",
                "tickers": ["XOM"],
                "published_at": "2026-08-01T11:00:00Z",
            },
        ]
    )
    result = rag.search("NVIDIA AI accelerator demand", top_k=1)
    assert result[0]["id"] == "ai"


def test_offline_answer_keeps_research_boundary(tmp_path) -> None:
    rag = make_rag(tmp_path)
    rag.upsert_documents(
        [
            {
                "id": "source-1",
                "title": "Market breadth",
                "summary": "Breadth improved across sectors.",
                "source": "Test",
                "url": "https://example.com",
                "tickers": ["SPY"],
                "published_at": "2026-08-01T12:00:00Z",
            }
        ]
    )
    response = rag.answer(
        "How should I use my weekly contribution?",
        "weekly_allocation",
        {"portfolio": {"portfolio_value": 1000}, "leaders": [{"ticker": "SPY"}]},
    )
    assert "Paper-allocation" in response["answer"]
    assert "does not" in response["answer"] or "not" in response["answer"]
    assert response["sources"]
    assert response["model"] == "northstar-offline-research-brief"
