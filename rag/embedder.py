# rag/embedder.py
import os
from functools import lru_cache
from langchain_community.embeddings import HuggingFaceEmbeddings

@lru_cache(maxsize=1)
def get_embedding_model():
    model_name = os.getenv("EMBEDDING_MODEL", "kornwtp/ConGen-model-wangchanberta")

    # ใช้ HF_HOME เป็นแคชหลัก (คุณตั้งไว้แล้วใน .env)
    # ไม่จำเป็นต้องส่ง cache_folder ซ้ำหลายที่
    cache_folder = os.getenv("HF_HOME") or os.getenv("SENTENCE_TRANSFORMERS_HOME")

    model_kwargs = {}
    encode_kwargs = {"normalize_embeddings": True}

    # ✅ กันชน: ถ้ามีใครใส่ cache_folder มาทาง model_kwargs ให้ลบทิ้ง
    model_kwargs.pop("cache_folder", None)
    model_kwargs.pop("cache_dir", None)

    # ✅ ส่ง cache แค่ “ทางเดียว”
    return HuggingFaceEmbeddings(
        model_name=model_name,
        model_kwargs=model_kwargs,
        encode_kwargs=encode_kwargs,
        cache_folder=cache_folder,   # <— ใส่ตรงนี้อย่างเดียวพอ
    )
