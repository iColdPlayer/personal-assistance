from functools import lru_cache
from pathlib import Path

from fastembed import TextEmbedding
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_text_splitters import RecursiveCharacterTextSplitter

from .emails import gmail

STORE_FILE = Path(".vectors.json")


class LocalEmbeddings(Embeddings):
    """offline embeddings (ONNX, no torch). Model downloads once."""

    def __init__(self, model: str = "BAAI/bge-small-en-v1.5"):
        self._model = TextEmbedding(model_name=model)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [v.tolist() for v in self._model.embed(texts)]

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


@lru_cache(maxsize=1)
def store() -> InMemoryVectorStore:
    emb = LocalEmbeddings()
    if STORE_FILE.exists():
        return InMemoryVectorStore.load(str(STORE_FILE), emb)
    return InMemoryVectorStore(emb)


_splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100)


def index_emails(query: str = "in:inbox", n: int = 10) -> int:
    """Fetch emails and embed only new ones not already in the store."""
    emails = gmail.list_emails(query, n)
    vector_store = store()
    existing_ids = set(vector_store.store.keys())

    docs, ids = [], []
    new_count = 0
    for e in emails:
        if f"{e['id']}:0" in existing_ids:
            # Already indexed, skip re-embedding!
            continue
        new_count += 1
        text = (
            f"From: {e['from']}\nSubject: {e['subject']}\nDate:"
            f" {e['date']}\n\n{e['body']}"
        )
        for i, chunk in enumerate(_splitter.split_text(text)):
            meta = {k: e[k] for k in ("id", "from", "subject", "date")}
            docs.append(Document(page_content=chunk, metadata=meta))
            ids.append(f"{e['id']}:{i}")

    if docs:
        vector_store.add_documents(docs, ids=ids)
        vector_store.dump(str(STORE_FILE))
    return new_count


def search(question: str, k: int = 4) -> list[Document]:
    return store().similarity_search(question, k=k)
