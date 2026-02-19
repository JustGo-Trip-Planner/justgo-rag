# rag/loader.py
import os
from typing import List
from langchain_core.documents import Document
from rag.pdf_loader import load_pdf_documents

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEFAULT_DATA_DIR = os.path.join(PROJECT_ROOT, "data")
DEFAULT_PDF_DIR = os.path.join(DEFAULT_DATA_DIR, "pdf")

def load_all_documents(pdf_dir: str = DEFAULT_PDF_DIR) -> List[Document]:
    # ✅ PDF only
    return load_pdf_documents(pdf_dir)
