import os
import re
import logging
import threading
import pdfplumber
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain_core.embeddings import Embeddings
from sentence_transformers import SentenceTransformer
from langchain_core.documents import Document

logger = logging.getLogger(__name__)

FAISS_DB_PATH = "faiss_index"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"

_init_lock = threading.RLock()
_embedding_model = None
_embeddings = None
_vector_store = None
_vector_store_path: str | None = None
_hf_authenticated = False


def authenticate_huggingface():
    global _hf_authenticated

    if _hf_authenticated:
        return

    token = os.getenv("HF_TOKEN")

    if token:
        try:
            from huggingface_hub import login
            login(token=token)
            logger.info("HuggingFace authentication complete.")
        except Exception:
            logger.error("HuggingFace login failed; continuing without it")

    _hf_authenticated = True


def get_embedding_model() -> SentenceTransformer:
    global _embedding_model
    if _embedding_model is None:
        with _init_lock:
            if _embedding_model is None:
                authenticate_huggingface()
                logger.info("Loading embedding model...")
                _embedding_model = SentenceTransformer(EMBEDDING_MODEL)
    return _embedding_model


class _CachedEmbeddings(Embeddings):
    """LangChain embeddings wrapper backed by the global SentenceTransformer."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        model = get_embedding_model()
        vectors = model.encode(
            texts,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )
        return vectors.tolist()

    def embed_query(self, text: str) -> list[float]:
        model = get_embedding_model()
        vector = model.encode(
            [text],
            convert_to_numpy=True,
            normalize_embeddings=True,
        )
        return vector[0].tolist()


def get_embeddings() -> Embeddings:
    global _embeddings
    if _embeddings is None:
        with _init_lock:
            if _embeddings is None:
                get_embedding_model()
                _embeddings = _CachedEmbeddings()
    return _embeddings


def get_vector_store(path=None):
    """Load and cache the FAISS index globally — never reload per request."""
    global _vector_store, _vector_store_path
    load_path = os.path.abspath(path or FAISS_DB_PATH)
    if _vector_store is not None and _vector_store_path == load_path:
        return _vector_store
    with _init_lock:
        if _vector_store is not None and _vector_store_path == load_path:
            return _vector_store
        logger.info("Loading FAISS index from %s...", load_path)
        _vector_store = FAISS.load_local(
            load_path,
            get_embeddings(),
            allow_dangerous_deserialization=True,
        )
        _vector_store_path = load_path
        return _vector_store


def extract_text(file_path):
    print(f"Reading: {file_path}...")
    raw = ''
    try:
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    # CLEANING: Fixes the 'broken word' issue common in WHO PDFs
                    text = re.sub(r'(\w)-\n(\w)', r'\1\2', text) # Joins hyphenated words
                    text = re.sub(r'\s+', ' ', text) # Removes weird spacing
                    raw += text + "\n"
    except Exception as e:
        print(f"Error reading {file_path}: {e}")
    return raw

def create_vector_store(documents):
    embeddings = get_embeddings()
    # Use default L2 — with normalized vectors, L2 and cosine rank identically
    # Score range becomes 0.0 (identical) to 2.0 (opposite), NOT 0–1
    vector_db = FAISS.from_documents(documents, embeddings)
    vector_db.save_local(FAISS_DB_PATH)
    global _vector_store, _vector_store_path
    _vector_store = vector_db
    _vector_store_path = FAISS_DB_PATH
    return vector_db


def search_detailed(query: str, k: int = 4, threshold: float = 1.15) -> tuple[str, list[dict]]:
    """Return (context_text, chunks). chunks are the k closest hits; `used` = L2 score <= threshold."""
    if not query.strip():
        return "", []
    chunks, injected = [], []
    for doc, score in get_vector_store().similarity_search_with_score(query, k=k):
        source = doc.metadata.get("source", "Unknown Manual")
        used = bool(score <= threshold)
        if used:
            injected.append(f"[Source: {source}]\n{doc.page_content}")
        chunks.append({
            "source": source,
            "score": round(float(score), 3),
            "used": used,
            "snippet": " ".join(doc.page_content.split())[:140],
        })
    return "\n\n".join(injected), chunks


def build_vector_store_from_folder(folder_path="data"):
    if not os.path.exists(folder_path):
        print(f"[ERROR] Error: Folder {folder_path} not found.")
        return None

    print(f"[INGESTION] Starting Full Ingestion from: {folder_path}")
    
    all_documents = []
    for filename in os.listdir(folder_path):
        if filename.lower().endswith(".pdf"):
            path = os.path.join(folder_path, filename)
            
            # Extracting text
            text = extract_text(path)
            
            if text.strip():
                # Create a Document object with metadata
                doc = Document(
                    page_content=text, 
                    metadata={"source": filename}
                )
                all_documents.append(doc)
            else:
                print(f"[WARNING] Warning: {filename} is empty or unreadable.")
    
    if not all_documents:
        print("❌ No valid text found in any PDFs. Check your data folder!")
        return None
        
    # 1. Split documents — micro-chunks preserve metadata automatically
    print(f"Chopping {len(all_documents)} documents into micro-chunks...")
    splitter = RecursiveCharacterTextSplitter(chunk_size=500, chunk_overlap=80)
    final_chunks = splitter.split_documents(all_documents)
    
    # 2. Create the Vector Database with normalized embeddings + default L2
    print(f"[VECTORIZATION] Vectorizing {len(final_chunks)} chunks with MiniLM...")
    print(f"Starting batch vectorization of {len(final_chunks)} chunks...")
    vector_db = create_vector_store(final_chunks)
    
    print(f"[SUCCESS] Full Vector Vault created and saved to '{FAISS_DB_PATH}'!")
    return vector_db
