import os
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM, pipeline
from langchain_community.vectorstores import FAISS
from langchain_huggingface import HuggingFacePipeline
from langchain.chains import RetrievalQA
from rag.embedder import get_embedding_model
from rag.utils import sanitize_folder_name

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
VECTOR_STORE_DIR = os.path.join(PROJECT_ROOT, "embedding")

# print("⚙️ Initializing global LLM pipeline...")
# print("🧠 Checking CUDA:", torch.cuda.is_available())
# model_name = "scb10x/llama3.2-typhoon2-1b-instruct"
# cache_dir = "D:/hf_cache"

# tokenizer = AutoTokenizer.from_pretrained(model_name, cache_dir=cache_dir)
# model = AutoModelForCausalLM.from_pretrained(model_name, cache_dir=cache_dir, device_map="cpu")
# hf_pipeline = pipeline(
#     task="text-generation",
#     model=model,
#     tokenizer=tokenizer,
#     max_new_tokens=1024,
#     do_sample=True,
#     temperature=0.3,
#     top_p=0.9,
# )
# llm_pipeline = HuggingFacePipeline(pipeline=hf_pipeline)
# print("✅ LLM pipeline ready.")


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
    return FAISS.load_local(folder_path, embeddings, allow_dangerous_deserialization=True)


def vector_store_exists(province: str) -> bool:
    folder_path = _get_vector_folder(province)
    return (
        os.path.exists(os.path.join(folder_path, "index.faiss")) and
        os.path.exists(os.path.join(folder_path, "index.pkl"))
    )

def get_rag_pipeline(vector_store):
    print("🚀 Building RAG chain with cached LLM...")
    return RetrievalQA.from_chain_type(
        # llm=llm_pipeline,
        retriever=vector_store.as_retriever(search_kwargs={"k": 10}),
        return_source_documents=True,
    )
