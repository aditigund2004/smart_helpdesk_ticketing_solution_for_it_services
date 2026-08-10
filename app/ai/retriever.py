import faiss
import numpy as np
from app.ai.embeddings import get_embedding

index = faiss.IndexFlatL2(384)
documents = []

def add_documents(docs):
    global documents
    embeddings = [get_embedding(doc) for doc in docs]
    index.add(np.array(embeddings))
    documents.extend(docs)

def retrieve(query, k=3):
    query_vector = np.array([get_embedding(query)])
    distances, indices = index.search(query_vector, k)
    return [documents[i] for i in indices[0]]