from langchain_huggingface import HuggingFaceEmbeddings
from functools import lru_cache
import numpy as np
import faiss
import os
from typing import List
import warnings

@lru_cache(maxsize=1)
def get_embedding_model():
    model_name = "kornwtp/ConGen-model-wangchanberta"

    warnings.filterwarnings(
        "ignore",
        message=r".*copying from a non-meta parameter in the checkpoint to a meta parameter.*",
        category=UserWarning,
    )

    return HuggingFaceEmbeddings(
        model_name=model_name,
        model_kwargs={
            "device": "cpu",
        },
        encode_kwargs={
            "normalize_embeddings": False,
        },
    )

def load_index(index_dir: str) -> faiss.Index:
    index_path = os.path.join(index_dir, "index.faiss")
    index = faiss.read_index(index_path)
    return index

def get_query_embedding(province: str, interests: List[str]) -> np.ndarray:
    model = get_embedding_model()
    text = province + " " + " ".join(interests)

    vec = model.embed_query(text)
    return np.array([vec], dtype="float32")