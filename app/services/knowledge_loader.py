from app.ai.retriever import add_documents

def load_knowledge():
    with open("app/data/documents.txt", "r", encoding="utf-8") as f:
        docs = f.readlines()

    docs = [doc.strip() for doc in docs if doc.strip()]
    add_documents(docs)

    print("✅ Knowledge Base Loaded")