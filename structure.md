justgo_rag/
│
├── data/
│ ├── attraction.json
│ ├── accommodation.json
│ └── restaurant.json
│
├── embedding/
│ └── faiss_index/ # Vector store ที่ save แล้ว
│
├── rag/
│ ├── **init**.py
│ ├── loader.py # Load + parse JSON เป็น Documents
│ ├── embedder.py # สร้างและโหลด FAISS index
│ ├── retriever.py # LangChain RAG retriever
│  
│
├── prompt/
│ └── builder.py # สร้าง prompt จาก input ของผู้ใช้
│
├── script/
│ └── run.py # รัน pipeline แบบ CLI
│
├── .env
├── requirements.txt
└── README.md
