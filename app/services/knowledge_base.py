from app import mysql
from MySQLdb.cursors import DictCursor
from flask import has_request_context, session


# ---------------- GET ARTICLES BY CATEGORY ----------------
def get_articles_by_category(category):

    cur = mysql.connection.cursor(DictCursor)

    query = "SELECT * FROM knowledge_base WHERE category=%s"
    args = [category]
    if has_request_context() and session.get("role") != "super_admin":
        query += " AND company_id=%s"
        args.append(session.get("company_id"))
    query += " ORDER BY created_at DESC"
    cur.execute(query, tuple(args))

    articles = cur.fetchall()

    cur.close()

    return articles


# ---------------- GET ARTICLE BY ID ----------------
def get_article_by_id(article_id):

    cur = mysql.connection.cursor(DictCursor)

    query = "SELECT * FROM knowledge_base WHERE id=%s"
    args = [article_id]
    if has_request_context() and session.get("role") != "super_admin":
        query += " AND company_id=%s"
        args.append(session.get("company_id"))
    cur.execute(query, tuple(args))

    article = cur.fetchone()

    cur.close()

    return article
