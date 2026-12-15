import os

import pytest

os.environ["APP_ENV"] = "testing"
os.environ["SECRET_KEY"] = "test-only-secret-key-not-for-production"

from app import create_app

def test_user_dashboard_logged_in(client):
    
    with client.session_transaction() as sess:
        sess["user_id"] = 6
        sess["name"] = "adiiti"

    response = client.get("/ticket/dashboard")

    assert response.status_code == 200

@pytest.fixture
def app():
    app = create_app()
    app.config["TESTING"] = True
    return app

@pytest.fixture
def client(app):
    return app.test_client()