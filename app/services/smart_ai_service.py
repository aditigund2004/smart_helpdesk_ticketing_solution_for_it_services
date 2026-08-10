from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity
from app.ai.ai_classifier import detect_category
from app.services.ai_service import ask_ai

model = SentenceTransformer('all-MiniLM-L6-v2')

knowledge_base = {
    "login issue": [
        "Check username and password",
        "Ensure Caps Lock is OFF",
        "Try resetting your password",
        "Contact admin if issue continues"
    ],
    "password reset": [
        "Go to reset password page",
        "Enter your registered email",
        "Check your email inbox",
        "Click on reset link",
        "Create a new password"
    ],
    "vpn issue": [
        "Check internet connection",
        "Reconnect VPN",
        "Restart VPN client"
    ],
    "email issue": [
        "Check email credentials",
        "Verify mail server settings",
        "Restart email application"
    ]
}

kb_questions = list(knowledge_base.keys())
kb_embeddings = model.encode(kb_questions)


def format_steps(topic, steps):
    return f"I understand you're facing a {topic}.\n\nPlease follow these steps:\n" + \
           "\n".join([f"{i+1}. {step}" for i, step in enumerate(steps)])

def get_best_match(user_query, history=None):
    user_query = user_query.lower().strip()
    
    corrections = {
        "passsword": "password",
        "passwrod": "password",
        "mail": "email",
        "registerd": "registered",
        "forgt": "forgot"
    }

    for wrong, correct in corrections.items():
        user_query = user_query.replace(wrong, correct)   
    
    # 🔥 Detect category
    category = detect_category(user_query)

    try:
        system_prompt = f"""
        You are a professional IT Helpdesk Assistant.

        User issue category: {category}
        
        Understand even if user has spelling mistakes.

        Instructions:
        - Give clear step-by-step solutions
        - Be specific (not generic)
        - If software install → give full steps
        - If login issue → give troubleshooting
        - If unclear → ask follow-up questions
        - Keep answers short and structured
        
        If it's a password issue → guide reset
        If it's email issue → guide mail troubleshooting
        """
        
        
        if "vs code" in user_query or "visual studio code" in user_query:
            return """🔍 Category: Software

    To install VS Code:

    1. Go to https://code.visualstudio.com/
    2. Click Download
    3. Run the installer
    4. Select "Add to PATH"
    5. Click Install
    6. Launch VS Code

    Let me know if you need extensions setup 😊"""

        ai_reply = ask_ai(system_prompt + "\nUser: " + user_query, history)

        if ai_reply and "⚠️" not in ai_reply:
            return f"""
            🔍 **Category:** {category}

            {ai_reply}
            """

    except Exception as e:
        print("AI FAILED:", e)
        
    if history:
        last_user_msgs = [msg["content"] for msg in history if msg["role"] == "user"]

        if len(last_user_msgs) >= 2:
            previous = last_user_msgs[-2]

            # Example: follow-up understanding
            if "password" in previous and "not working" in user_query:
                return """It seems your password reset didn't work.

    Try this:
    1. Reset again
    2. Clear browser cache
    3. Try incognito mode
    4. Contact admin if still failing"""
    
    
    # 1. PASSWORD RESET (MOST SPECIFIC)
    if any(word in user_query for word in ["forgot", "reset", "forget"]):
        return format_steps("password reset", knowledge_base["password reset"])

    # 2. EMAIL ISSUES
    if "email" in user_query or "mail" in user_query:
        return format_steps("email issue", knowledge_base["email issue"])

    # 3. LOGIN ISSUES (GENERIC)
    if any(word in user_query for word in ["login", "invalid", "signin"]):
        return format_steps("login issue", knowledge_base["login issue"])        

    # LOGIN
    if any(word in user_query for word in ["login", "invalid", "password", "cannot login"]):
        return format_steps("login issue", knowledge_base["login issue"])

    # PASSWORD RESET
    if any(word in user_query for word in ["forgot password", "reset password"]):
        return format_steps("password reset", knowledge_base["password reset"])

    try:
        query_embedding = model.encode([user_query])
        similarities = cosine_similarity(query_embedding, kb_embeddings)[0]

        best_index = similarities.argmax()
        score = similarities[best_index]

        if score >= 0.6:
            topic = kb_questions[best_index]
            return format_steps(topic, knowledge_base[topic])

    except Exception as e:
        print("ML ERROR:", e)

    # 🔥 FINAL SAFE RESPONSE
    return "I'm here to help 🙂 Can you explain your issue in more detail?"