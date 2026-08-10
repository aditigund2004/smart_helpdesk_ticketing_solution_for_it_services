from app import mysql
from MySQLdb.cursors import DictCursor


# ---------------- GET ARTICLES BY CATEGORY ----------------
def get_articles_by_category(category):

    cur = mysql.connection.cursor(DictCursor)

    cur.execute("""
        SELECT * FROM knowledge_base
        WHERE category=%s
        ORDER BY created_at DESC
    """, (category,))

    articles = cur.fetchall()

    cur.close()

    return articles


# ---------------- GET ARTICLE BY ID ----------------
def get_article_by_id(article_id):

    cur = mysql.connection.cursor(DictCursor)

    cur.execute("""
        SELECT * FROM knowledge_base
        WHERE id=%s
    """, (article_id,))

    article = cur.fetchone()

    cur.close()

    return article