import os
from langchain_community.vectorstores import FAISS
from rag.embedder import get_embedding_model
from rag.utils import sanitize_folder_name

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
VECTOR_STORE_DIR = os.path.join(PROJECT_ROOT, "embedding")


def _get_vector_folder(province: str):
    folder = sanitize_folder_name(province)
    folder_path = os.path.join(VECTOR_STORE_DIR, folder)
    os.makedirs(folder_path, exist_ok=True)
    return folder_path


def save_vector_store(vector_store, province: str):
    folder_path = _get_vector_folder(province)
    vector_store.save_local(folder_path)
    print(f"💾 Saved vector store to {folder_path}")


def load_vector_store(province: str):
    folder_path = _get_vector_folder(province)
    embeddings = get_embedding_model()

    if not os.path.exists(os.path.join(folder_path, "index.faiss")):
        return None

    return FAISS.load_local(
        folder_path,
        embeddings,
        allow_dangerous_deserialization=True
    )


def vector_store_exists(province: str) -> bool:
    folder_path = _get_vector_folder(province)
    return (
        os.path.exists(os.path.join(folder_path, "index.faiss")) and
        os.path.exists(os.path.join(folder_path, "index.pkl"))
    )