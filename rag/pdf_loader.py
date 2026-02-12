# rag/pdf_loader.py
import os
from typing import List, Dict
from langchain_core.documents import Document
from langchain_community.document_loaders import PyPDFLoader

def _infer_meta_from_filename(filename: str) -> Dict[str, str]:
    base = os.path.splitext(os.path.basename(filename))[0]
    parts = base.split("_")

    meta = {
        "source_type": "pdf",
        "file_name": os.path.basename(filename),
        "program_code": "",
        "provider": "",
        "province": "",
    }

    if len(parts) >= 1:
        meta["province"] = parts[0].strip().lower()
    if len(parts) >= 3:
        meta["program_code"] = parts[2].strip()
    if len(parts) >= 4:
        meta["provider"] = parts[3].strip()

    return meta

def load_pdf_documents(pdf_root: str) -> List[Document]:
    documents: List[Document] = []

    if not os.path.exists(pdf_root):
        print(f"⚠️ PDF folder not found: {pdf_root}")
        return documents

    for root, _, files in os.walk(pdf_root):
        for f in files:
            if not f.lower().endswith(".pdf"):
                continue

            path = os.path.join(root, f)
            meta = _infer_meta_from_filename(path)

            loader = PyPDFLoader(path)
            pages = loader.load()

            for i, d in enumerate(pages):
                # ---- source tracing (match CSV keys) ----
                d.metadata["source_type"] = "pdf"
                d.metadata["source"] = f"pdf:{os.path.basename(path)}"
                d.metadata["source_file"] = os.path.basename(path)
                d.metadata["file_path"] = path
                d.metadata["page"] = i + 1

                # ---- inferred ----
                d.metadata.update(meta)

                if d.page_content and d.page_content.strip():
                    documents.append(d)

    print(f"✅ Loaded PDF documents: {len(documents)}")
    return documents
