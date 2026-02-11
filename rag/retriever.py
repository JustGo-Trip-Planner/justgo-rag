# rag/retriever.py
import os
from typing import Optional

from langchain_community.vectorstores import FAISS
from langchain.chains import RetrievalQA

from rag.embedder import get_embedding_model
from rag.utils import sanitize_folder_name

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
VECTOR_STORE_DIR = os.path.join(PROJECT_ROOT, "embedding")


def _safe_name(province_or_safe: str) -> str:
    """
    Accept either Thai province name or already-sanitized name.
    Always returns the sanitized folder name.
    """
    return sanitize_folder_name(province_or_safe)


def _vector_folder_path(province_or_safe: str) -> str:
    """
    Pure path builder. No folder creation here.
    """
    folder = _safe_name(province_or_safe)
    return os.path.join(VECTOR_STORE_DIR, folder)


def _index_paths(folder_path: str) -> tuple[str, str]:
    return (
        os.path.join(folder_path, "index.faiss"),
        os.path.join(folder_path, "index.pkl"),
    )


def ensure_vector_store_dir() -> None:
    os.makedirs(VECTOR_STORE_DIR, exist_ok=True)


def vector_store_exists(province_or_safe: str) -> bool:
    """
    IMPORTANT: No os.makedirs here (no side effects).
    Just check if FAISS artifacts exist.
    """
    folder_path = _vector_folder_path(province_or_safe)
    index_faiss, index_pkl = _index_paths(folder_path)
    return os.path.exists(index_faiss) and os.path.exists(index_pkl)


def save_vector_store(vector_store: FAISS, province_or_safe: str) -> str:
    """
    Create directories and save FAISS store.
    Returns the saved folder path.
    """
    ensure_vector_store_dir()
    folder_path = _vector_folder_path(province_or_safe)
    os.makedirs(folder_path, exist_ok=True)
    vector_store.save_local(folder_path)
    print(f"💾 Saved vector store to: {folder_path}")
    return folder_path


def load_vector_store(province_or_safe: str, embeddings: Optional[object] = None) -> FAISS:
    """
    Load FAISS store from disk.
    Raises a clear error if the store doesn't exist.
    """
    folder_path = _vector_folder_path(province_or_safe)
    index_faiss, index_pkl = _index_paths(folder_path)

    if not (os.path.exists(index_faiss) and os.path.exists(index_pkl)):
        raise FileNotFoundError(
            f"❌ Vector store not found for '{province_or_safe}'.\n"
            f"Expected files:\n- {index_faiss}\n- {index_pkl}\n"
            f"Tip: run build_vector_store('{province_or_safe}') first."
        )

    if embeddings is None:
        embeddings = get_embedding_model()

    return FAISS.load_local(folder_path, embeddings, allow_dangerous_deserialization=True)


def get_rag_pipeline(vector_store: FAISS):
    """
    Build RetrievalQA chain.
    NOTE: You commented out llm_pipeline; RetrievalQA normally needs an LLM.
    If you're not using LLM, you should not use RetrievalQA, just use retriever directly.
    """
    print("🚀 Building RAG chain...")
    return RetrievalQA.from_chain_type(
        # llm=llm_pipeline,  # if you have a HuggingFacePipeline/OpenAI LLM, plug it here
        retriever=vector_store.as_retriever(search_kwargs={"k": 10}),
        return_source_documents=True,
    )
