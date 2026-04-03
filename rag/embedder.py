from langchain_huggingface import HuggingFaceEmbeddings
from functools import lru_cache
import numpy as np
import faiss
import os
from typing import List

@lru_cache(maxsize=1)
def get_embedding_model():
    model_name = "kornwtp/ConGen-model-wangchanberta"
    return HuggingFaceEmbeddings(model_name=model_name)

def load_index(index_dir: str) -> faiss.Index:
    """
    โหลด FAISS index จากไฟล์ใน index_dir
    """
    index_path = os.path.join(index_dir, "index.faiss")
    index = faiss.read_index(index_path)
    return index

def get_query_embedding(province: str, interests: List[str]) -> np.ndarray:
    """
    แปลงข้อความ (province + interests) เป็น embedding vector
    คืน numpy array shape (1, dim)
    """
    model = get_embedding_model()
    text = province + " " + " ".join(interests)
    vecs = model.encode([text], convert_to_numpy=True)
    # convert เป็น float32
    return vecs.astype("float32")
