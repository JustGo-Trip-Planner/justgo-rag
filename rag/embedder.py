# rag/embedder.py
import os
from functools import lru_cache
from langchain_huggingface import HuggingFaceEmbeddings

# ใช้โมเดลเดิมของคุณ (มีอยู่จริงบน Hugging Face)
DEFAULT_EMBED_MODEL = "kornwtp/ConGen-model-wangchanberta"

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
HF_HOME = os.environ.get("HF_HOME", os.path.join(PROJECT_ROOT, ".hf"))
ST_HOME = os.environ.get("SENTENCE_TRANSFORMERS_HOME", os.path.join(HF_HOME, "sentence-transformers"))

# สร้างโฟลเดอร์กันพัง
os.makedirs(HF_HOME, exist_ok=True)
os.makedirs(ST_HOME, exist_ok=True)

@lru_cache(maxsize=1)
def get_embedding_model(model_name: str = DEFAULT_EMBED_MODEL):
    """
    ต้องใช้ embedding model เดียวกับที่ใช้ตอนสร้าง FAISS index
    ไม่งั้น dimension จะไม่ตรง / retrieval จะเพี้ยน
    """
    return HuggingFaceEmbeddings(
        model_name=model_name,
        cache_folder=ST_HOME,
        encode_kwargs={"normalize_embeddings": True},
    )
