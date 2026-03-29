import os
import re
from collections import defaultdict
from typing import Dict, List, Optional

from langchain_core.documents import Document
from langchain_community.vectorstores import FAISS

from rag.embedder import get_embeddings
from rag.loader import load_multiple_csv_documents


EMBEDDING_ROOT = "embedding"


def sanitize_folder_name(name: str) -> str:
    name = (name or "").strip()
    name = name.replace("จังหวัด", "").strip()
    name = re.sub(r"[^\wก-๙\-]+", "_", name)
    return name.strip("_")


def ensure_directory(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def split_documents_by_province(documents: List[Document]) -> Dict[str, List[Document]]:
    docs_by_province: Dict[str, List[Document]] = defaultdict(list)

    for doc in documents:
        province = str(doc.metadata.get("province", "")).strip()
        if province:
            docs_by_province[province].append(doc)

    return docs_by_province


def build_vector_store_from_documents(
    documents: List[Document],
    save_dir: str,
    model_name: Optional[str] = None,
) -> FAISS:
    if not documents:
        raise ValueError("documents is empty")

    embeddings = get_embeddings(model_name=model_name) if model_name else get_embeddings()
    ensure_directory(save_dir)

    vector_store = FAISS.from_documents(documents, embeddings)
    vector_store.save_local(save_dir)

    return vector_store


def build_vector_store_for_province(
    province: str,
    documents: List[Document],
    embedding_root: str = EMBEDDING_ROOT,
    model_name: Optional[str] = None,
) -> str:
    if not province:
        raise ValueError("province is required")
    if not documents:
        raise ValueError(f"documents for province '{province}' is empty")

    folder_name = sanitize_folder_name(province)
    save_dir = os.path.join(embedding_root, folder_name)

    build_vector_store_from_documents(
        documents=documents,
        save_dir=save_dir,
        model_name=model_name,
    )

    return save_dir


def build_all_vector_stores(
    file_configs: List[Dict[str, str]],
    embedding_root: str = EMBEDDING_ROOT,
    model_name: Optional[str] = None,
) -> Dict[str, str]:
    """
    file_configs ตัวอย่าง:
    [
        {"path": "data/tourism_attraction_locations.csv", "category": "attraction"},
        {"path": "data/tourism_hotels_locations.csv", "category": "hotel"},
        {"path": "data/tourism_restaurants_locations.csv", "category": "restaurant"},
        {"path": "data/tourism_shops_locations.csv", "category": "shop"},
    ]

    Returns
    -------
    Dict[str, str]
        mapping province -> save_dir
    """
    all_documents = load_multiple_csv_documents(file_configs)
    docs_by_province = split_documents_by_province(all_documents)

    if not docs_by_province:
        raise ValueError("No documents grouped by province")

    ensure_directory(embedding_root)

    output_paths: Dict[str, str] = {}

    for province, province_docs in docs_by_province.items():
        save_dir = build_vector_store_for_province(
            province=province,
            documents=province_docs,
            embedding_root=embedding_root,
            model_name=model_name,
        )
        output_paths[province] = save_dir
        print(f"✅ Built vector store for {province}: {save_dir} ({len(province_docs)} docs)")

    return output_paths


def load_vector_store(
    province: str,
    embedding_root: str = EMBEDDING_ROOT,
    model_name: Optional[str] = None,
) -> FAISS:
    if not province:
        raise ValueError("province is required")

    folder_name = sanitize_folder_name(province)
    save_dir = os.path.join(embedding_root, folder_name)

    if not os.path.exists(save_dir):
        raise FileNotFoundError(
            f"Vector store not found for province '{province}' at: {save_dir}"
        )

    embeddings = get_embeddings(model_name=model_name) if model_name else get_embeddings()

    return FAISS.load_local(
        save_dir,
        embeddings,
        allow_dangerous_deserialization=True,
    )


def retrieve_documents(
    province: str,
    query: str,
    k: int = 15,
    embedding_root: str = EMBEDDING_ROOT,
    model_name: Optional[str] = None,
) -> List[Document]:
    if not query or not query.strip():
        raise ValueError("query is required")

    vector_store = load_vector_store(
        province=province,
        embedding_root=embedding_root,
        model_name=model_name,
    )

    docs = vector_store.similarity_search(query, k=k)
    return docs


def build_context_from_docs(documents: List[Document], max_docs: Optional[int] = None) -> str:
    if not documents:
        return ""

    selected_docs = documents[:max_docs] if max_docs is not None else documents
    return "\n\n".join(doc.page_content for doc in selected_docs)