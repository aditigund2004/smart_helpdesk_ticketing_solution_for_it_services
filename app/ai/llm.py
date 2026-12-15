import logging
import requests
import os

logger = logging.getLogger(__name__)
API_KEY = os.getenv("GROQ_API_KEY")

def call_llm(prompt):
    if not API_KEY:
        return "AI service is not configured."

    try:
        url = "https://api.groq.com/openai/v1/chat/completions"

        headers = {
            "Authorization": f"Bearer {API_KEY}",
            "Content-Type": "application/json"
        }

        data = {
            "model": "llama-3.1-8b-instant",
            "messages": [
                {"role": "user", "content": prompt}
            ]
        }
    
        response = requests.post(url, headers=headers, json=data)

        if response.status_code != 200:
            logger.warning("Groq request failed with HTTP status %s", response.status_code)
            return "AI provider request failed."
        return response.json()["choices"][0]["message"]["content"]

    except Exception as exc:
        logger.warning("Groq request failed (%s)", type(exc).__name__)
        return "AI provider request failed."