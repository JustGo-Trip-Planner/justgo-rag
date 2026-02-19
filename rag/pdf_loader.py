# rag/pdf_loader.py
import os
from typing import List, Dict
from langchain_core.documents import Document
from langchain_community.document_loaders import PyPDFLoader

def _infer_meta_from_filename(file_path: str) -> Dict[str, str]:
    # Example: Chonburi_DayTrip_Chon03_PCTTour.pdf
    base = os.path.splitext(os.path.basename(file_path))[0]
    parts = base.split("_")

    meta = {
        "source_type": "pdf",
        "source": f"pdf:{os.path.basename(file_path)}",
        "source_file": os.path.basename(file_path),
        "file_path": file_path,
        "file_name": os.path.basename(file_path),
        "program_code": "",
        "provider": "",
        "province": "",
    }

    if len(parts) >= 1:
        meta["province"] = parts[0].strip().lower()  # chonburi
    if len(parts) >= 3:
        meta["program_code"] = parts[2].strip()      # Chon03
    if len(parts) >= 4:
        meta["provider"] = parts[3].strip()          # PCTTour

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
            pages = loader.load()  # 1 doc ต่อ 1 หน้า

            for i, d in enumerate(pages):
                d.metadata.update(meta)
                d.metadata["page"] = i + 1

                if d.page_content and d.page_content.strip():
                    documents.append(d)

    print(f"✅ Loaded PDF documents: {len(documents)}")
    return documents
