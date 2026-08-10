from flask import Blueprint, render_template
from app.services.knowledge_base import get_articles_by_category, get_article_by_id

kb = Blueprint("kb", __name__)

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