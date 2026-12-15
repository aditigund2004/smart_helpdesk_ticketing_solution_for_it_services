from flask import Blueprint, render_template, session
from app.services.knowledge_base import get_articles_by_category, get_article_by_id
from app.services.feature_service import check_feature_access
from app.services.rbac_service import deny_permission, has_permission

kb = Blueprint("kb", __name__)


@kb.before_request
def check_kb_feature():
    cid = session.get("company_id")
    if session.get("user_id") and session.get("role") != "super_admin":
        if not has_permission("kb.articles", "view"):
            return deny_permission("kb.articles", "view")
        access = check_feature_access("knowledge_base", cid, track=True)
        if not access["allowed"]:
            return render_template(
                "feature_blocked.html",
                feature_name="Knowledge Base",
                reason=access["reason"],
                code=access["code"],
            ), 403

@kb.route("/knowledge-base")
def knowledge_base():

    articles = get_articles_by_category("Accounts & Passwords")

    return render_template(
        "user/knowledge_base.html",
        articles=articles
    )

@kb.route("/category/<category>")
def category_articles(category):


    articles = get_articles_by_category(category)

    return render_template(
        "user/category_articles.html",
        articles=articles,
        category=category
    )
    

@kb.route("/article/<int:id>")
def article_detail(id):

    article = get_article_by_id(id)

    return render_template(
        "user/article_detail.html",
        article=article
    )