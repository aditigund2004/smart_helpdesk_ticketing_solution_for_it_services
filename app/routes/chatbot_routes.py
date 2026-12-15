from flask import Blueprint, render_template, request, jsonify, session
from app.services.chat_service import get_response
from app.services.feature_service import check_feature_access, get_feature_config
from app.services.rbac_service import deny_permission, has_permission

chatbot_bp = Blueprint("chatbot", __name__, url_prefix="/chatbot")


@chatbot_bp.before_request
def require_employee():
    if session.get("role") != "user" or not session.get("user_id"):
        return jsonify({"error": "Sign in with an employee account to use the assistant."}), 403
    req_action = "create" if request.path == "/chatbot/ask" else "view"
    if not has_permission("chatbot.assistant", req_action):
        return deny_permission("chatbot.assistant", req_action, is_api=(request.path == "/chatbot/ask"))
    ai_cfg = get_feature_config("ai_chatbot")
    if not ai_cfg.get("chatbot_enabled", True):
        msg = "AI Chatbot is disabled in platform configuration."
        if request.path == "/chatbot/ask":
            return jsonify({"error": msg}), 403
        return render_template("feature_blocked.html", feature_name="AI Support Chatbot", reason=msg, code="disabled_global"), 403
    access = check_feature_access("chatbot", session.get("company_id"), track=(request.path == "/chatbot/ask"))
    if not access["allowed"]:
        if request.path == "/chatbot/ask":
            return jsonify({"error": access["reason"]}), 403
        return render_template("feature_blocked.html", feature_name="AI Support Chatbot", reason=access["reason"], code=access["code"]), 403

# ✅ NEW ROUTE (THIS FIXES YOUR ERROR)
@chatbot_bp.route("/chat", methods=["GET"])
def chat_ui():
    ai_cfg = get_feature_config("ai_chatbot")
    return render_template("chatbot/chat_ui.html", chatbot_greeting=ai_cfg.get("chatbot_greeting"))

@chatbot_bp.route("/ask", methods=["POST"])
def ask_bot():
    data = request.json
    user_query = data.get("message")

    if not user_query:
        return jsonify({"error": "Message is required"}), 400

    response = get_response(user_query)
    if not response:
        response = get_feature_config("ai_chatbot").get("chatbot_fallback_message", "Please submit a support ticket.")

    try:
        from app.models.saas_model import platform_setting
        cur_val = int(platform_setting("metric_chatbot_requests") or 0)
        platform_setting("metric_chatbot_requests", str(cur_val + 1))
    except Exception:
        pass

    return jsonify({
        "query": user_query,
        "response": response
    })
