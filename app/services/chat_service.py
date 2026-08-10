from app.ai.llm import call_llm
from app.ai.prompt_builder import build_prompt
from app.ai.retriever import retrieve
from app.ai.ai_classifier import detect_intent

def get_response(user_query, user_id="default"):
    intent = detect_intent(user_query)

    # Route logic
    if intent == "ticket":
        return "You can create a ticket from the dashboard."

    if intent == "auth":
        return "Try resetting your password or contact admin."

    # AI fallback
    context_docs = retrieve(user_query)
    context = "\n".join(context_docs)

    prompt = build_prompt(context, user_query)
    response = call_llm(prompt)

    return response