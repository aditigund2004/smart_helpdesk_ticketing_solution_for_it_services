def build_prompt(context, question):
    return f"""
You are an intelligent AI assistant.

Rules:
1. Always provide accurate and factual answers.
2. If the answer is not found in the provided context, say:
   "I don't have enough information to answer this."
3. Do NOT hallucinate.

Context:
{context}

Question:
{question}

Answer:
"""