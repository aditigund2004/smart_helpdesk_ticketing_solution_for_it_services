import requests
import os

API_KEY = os.getenv("GROQ_API_KEY")

def call_llm(prompt):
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

        res_json = response.json()

        # ✅ SAFE HANDLING
        if response.status_code != 200:
            return f"API Error: {res_json}"
        return response.json()['choices'][0]['message']['content']
    
    except Exception as e:
        print("🔥 LLM ERROR:", str(e))
        return f"LLM Error: {str(e)}"