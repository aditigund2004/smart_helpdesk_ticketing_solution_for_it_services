import logging
import os

import google.generativeai as genai

logger = logging.getLogger(__name__)

genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

model = genai.GenerativeModel("gemini-pro")

def ask_ai(user_query, history=None):
    try:
        formatted_history = []
    
        if history:
            for msg in history:
                role = "user" if msg["role"] == "user" else "model"
                formatted_history.append({
                    "role": role,
                    "parts": [msg["content"]]
                })

        chat = model.start_chat(history=formatted_history)
        response = chat.send_message(user_query)

        return response.text

    except Exception as exc:
        logger.warning("Gemini request failed (%s)", type(exc).__name__)
        return "⚠️ AI temporarily unavailable"