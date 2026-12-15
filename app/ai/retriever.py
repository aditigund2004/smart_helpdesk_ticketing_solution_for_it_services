import numpy as np
from app.ai.embeddings import get_embedding

try:
    import faiss
    index = faiss.IndexFlatL2(384)
except ImportError:
    # Keep the help center usable on platforms without a FAISS wheel (notably
    # some Windows/Python combinations); this small in-memory fallback uses
    # the same squared-L2 ranking as IndexFlatL2.
    index = None

documents = []
_vectors = []

def add_documents(docs):
    global documents
    if not docs:
        return
    embeddings = [get_embedding(doc) for doc in docs]
    vectors = np.asarray(embeddings, dtype="float32")
    if index is not None:
        index.add(vectors)
    else:
        _vectors.extend(vectors)
    documents.extend(docs)

def retrieve(query, k=3):
    if not documents:
        return []
    query_vector = np.array([get_embedding(query)])
    if index is not None:
        _, indices = index.search(query_vector, min(k, len(documents)))
        return [documents[i] for i in indices[0] if i >= 0]
    distances = np.sum((np.asarray(_vectors) - query_vector[0]) ** 2, axis=1)
    nearest = np.argsort(distances)[:k]
    return [documents[i] for i in nearest]
