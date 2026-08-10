from flask import Blueprint, render_template, request, jsonify
from app.services.chat_service import get_response

chatbot_bp = Blueprint("chatbot", __name__, url_prefix="/chatbot")

# ✅ NEW ROUTE (THIS FIXES YOUR ERROR)
@chatbot_bp.route("/chat", methods=["GET"])
def chat_ui():
    return render_template("chatbot/chat_ui.html")

@chatbot_bp.route("/ask", methods=["POST"])
def ask_bot():
    data = request.json
    user_query = data.get("message")

    if not user_query:
        return jsonify({"error": "Message is required"}), 400

    response = get_response(user_query)

    return jsonify({
        "query": user_query,
        "response": response
    })