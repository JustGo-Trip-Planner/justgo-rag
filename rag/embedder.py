# rag/embedder.py
import os
from functools import lru_cache
from langchain_community.embeddings import HuggingFaceEmbeddings

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
HF_CACHE_DIR = os.path.join(PROJECT_ROOT, "hf_cache")

# บังคับใช้ cache ในโปรเจกต์นี้เท่านั้น
os.makedirs(HF_CACHE_DIR, exist_ok=True)
os.makedirs(os.path.join(HF_CACHE_DIR, "hub"), exist_ok=True)
os.makedirs(os.path.join(HF_CACHE_DIR, "transformers"), exist_ok=True)
os.makedirs(os.path.join(HF_CACHE_DIR, "sentence_transformers"), exist_ok=True)
os.makedirs(os.path.join(HF_CACHE_DIR, "assets"), exist_ok=True)
os.makedirs(os.path.join(HF_CACHE_DIR, "xet"), exist_ok=True)

# override env เดิมทั้งหมด กันปัญหา path เก่าชี้ไป D:\
os.environ["HF_HOME"] = HF_CACHE_DIR
os.environ["HF_HUB_CACHE"] = os.path.join(HF_CACHE_DIR, "hub")
os.environ["TRANSFORMERS_CACHE"] = os.path.join(HF_CACHE_DIR, "transformers")
os.environ["SENTENCE_TRANSFORMERS_HOME"] = os.path.join(HF_CACHE_DIR, "sentence_transformers")
os.environ["HF_ASSETS_CACHE"] = os.path.join(HF_CACHE_DIR, "assets")
os.environ["HF_XET_CACHE"] = os.path.join(HF_CACHE_DIR, "xet")
os.environ["HF_HUB_DISABLE_XET"] = "1"

@lru_cache(maxsize=1)
def get_embedding_model():
    model_name = os.getenv("EMBEDDING_MODEL", "kornwtp/ConGen-model-wangchanberta")

    return HuggingFaceEmbeddings(
        model_name=model_name,
        cache_folder=HF_CACHE_DIR,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True},
    )