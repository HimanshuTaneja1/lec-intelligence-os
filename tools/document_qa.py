"""
LEC Intelligence OS — DocumentQATool
FAISS + OpenAI embeddings + MMR retrieval + cross-encoder reranking.
Index loaded once at startup as singleton.
"""
from __future__ import annotations

import asyncio
import os
import time
from datetime import datetime
from pathlib import Path

from loguru import logger

from agent.state import ToolResult
from tools.base import BaseTool

_FAISS_INDEX = None
_CROSS_ENCODER = None
_INDEX_LOCK = asyncio.Lock()


def _build_index_sync() -> tuple:
    from langchain_openai import OpenAIEmbeddings
    from langchain_community.vectorstores import FAISS
    from langchain.text_splitter import RecursiveCharacterTextSplitter
    from sentence_transformers import CrossEncoder

    docs_path = Path("data/documents")
    embeddings = OpenAIEmbeddings(
        model="text-embedding-3-small",
        openai_api_key=os.environ["OPENAI_API_KEY"],
    )
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=512,
        chunk_overlap=64,
        separators=["\n\n", "\n", " ", ""],
    )
    all_docs = []
    for fpath in docs_path.glob("*.txt"):
        text = fpath.read_text(encoding="utf-8", errors="ignore")
        chunks = splitter.create_documents(
            [text],
            metadatas=[{"source": fpath.name, "type": "lec_knowledge"}],
        )
        all_docs.extend(chunks)

    index = FAISS.from_documents(all_docs, embeddings)
    encoder = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
    logger.info(f"FAISS index built: {len(all_docs)} chunks from {docs_path}")
    return index, encoder


async def get_index():
    global _FAISS_INDEX, _CROSS_ENCODER
    if _FAISS_INDEX is not None:
        return _FAISS_INDEX, _CROSS_ENCODER
    async with _INDEX_LOCK:
        if _FAISS_INDEX is None:
            _FAISS_INDEX, _CROSS_ENCODER = await asyncio.to_thread(_build_index_sync)
    return _FAISS_INDEX, _CROSS_ENCODER


class DocumentQATool(BaseTool):
    name = "document_qa"
    description = (
        "Query LEC's internal knowledge base of AI research, UK regulations, "
        "robotics compliance guides, and UK-China trade documentation. "
        "Uses semantic search with cross-encoder reranking."
    )

    async def run(self, query: str, step_id: int = 0) -> ToolResult:
        start = time.monotonic()
        try:
            index, encoder = await get_index()

            docs = await asyncio.to_thread(
                index.max_marginal_relevance_search,
                query, k=5, fetch_k=20, lambda_mult=0.5,
            )

            if encoder and docs:
                pairs = [[query, doc.page_content] for doc in docs]
                scores = await asyncio.to_thread(encoder.predict, pairs)
                ranked = sorted(zip(scores, docs), key=lambda x: x[0], reverse=True)
                docs = [doc for _, doc in ranked[:3]]

            context = "\n\n---\n\n".join(
                f"[Source: {d.metadata.get('source', 'unknown')}]\n{d.page_content}"
                for d in docs
            )
            latency = (time.monotonic() - start) * 1000
            logger.info(f"DocumentQA: {len(docs)} chunks retrieved ({latency:.0f}ms)")
            return ToolResult(
                tool_name=self.name, step_id=step_id,
                status="success", output=context,
                latency_ms=latency, timestamp=datetime.utcnow(),
            )
        except Exception as e:
            return ToolResult(
                tool_name=self.name, step_id=step_id,
                status="error", error=f"{type(e).__name__}: {e}",
                latency_ms=(time.monotonic() - start) * 1000,
                timestamp=datetime.utcnow(),
            )