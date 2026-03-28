# rag/retriever.py
import os
import shutil
from typing import Optional
from langchain_community.vectorstores import FAISS

from rag.embedder import get_embedding_model
from rag.utils import sanitize_folder_name

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
VECTOR_STORE_DIR = os.path.join(PROJECT_ROOT, "embedding")


def _folder_path(province: str) -> str:
    safe = sanitize_folder_name(province)
    return os.path.join(VECTOR_STORE_DIR, safe)


def vector_store_exists(province: str) -> bool:
    p = _folder_path(province)
    return (
        os.path.exists(os.path.join(p, "index.faiss")) and
        os.path.exists(os.path.join(p, "index.pkl"))
    )


def delete_vector_store(province: str) -> None:
    p = _folder_path(province)
    if os.path.exists(p):
        shutil.rmtree(p, ignore_errors=True)


def save_vector_store(vs: FAISS, province: str) -> None:
    p = _folder_path(province)
    os.makedirs(p, exist_ok=True)
    vs.save_local(p)


def load_vector_store(province: str) -> Optional[FAISS]:
    p = _folder_path(province)
    if not os.path.exists(p):
        return None

    embeddings = get_embedding_model()
    try:
        return FAISS.load_local(
            p,
            embeddings,
            allow_dangerous_deserialization=True,
        )
    except Exception as e:
        print(f"❌ load_vector_store error for {province}: {e}")
        return None