import os
import numpy as np
import faiss
from typing import List
from langchain_huggingface import HuggingFaceEmbeddings

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
HF_CACHE_DIR = os.path.join(PROJECT_ROOT, "hf_cache")

os.makedirs(HF_CACHE_DIR, exist_ok=True)

# บังคับ cache ทุกส่วนให้อยู่ในโปรเจกต์
os.environ["HF_HOME"] = HF_CACHE_DIR
os.environ["HF_HUB_CACHE"] = os.path.join(HF_CACHE_DIR, "hub")
os.environ["HF_ASSETS_CACHE"] = os.path.join(HF_CACHE_DIR, "assets")
os.environ["HF_XET_CACHE"] = os.path.join(HF_CACHE_DIR, "xet")
os.environ["TRANSFORMERS_CACHE"] = os.path.join(HF_CACHE_DIR, "transformers")
os.environ["SENTENCE_TRANSFORMERS_HOME"] = os.path.join(HF_CACHE_DIR, "sentence_transformers")
os.environ["HF_HUB_DISABLE_XET"] = "1"

for p in [
    os.environ["HF_HOME"],
    os.environ["HF_HUB_CACHE"],
    os.environ["HF_ASSETS_CACHE"],
    os.environ["HF_XET_CACHE"],
    os.environ["TRANSFORMERS_CACHE"],
    os.environ["SENTENCE_TRANSFORMERS_HOME"],
]:
    os.makedirs(p, exist_ok=True)

def get_embedding_model():
    model_name = "kornwtp/ConGen-model-wangchanberta"
    return HuggingFaceEmbeddings(
        model_name=model_name,
        cache_folder=HF_CACHE_DIR,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": False},
    )

def load_index(index_dir: str) -> faiss.Index:
    index_path = os.path.join(index_dir, "index.faiss")
    return faiss.read_index(index_path)

def get_query_embedding(province: str, interests: List[str]) -> np.ndarray:
    model = get_embedding_model()
    text = province + " " + " ".join(interests)
    vec = model.embed_query(text)
    return np.array([vec], dtype="float32")