# script/build_vectors.py
import sys
import os
from dotenv import load_dotenv

load_dotenv()

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from prompt.builder import build_all_vector_stores

if __name__ == "__main__":
    build_all_vector_stores()