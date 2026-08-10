import pytest
from app import create_app
from app.models.ticket_model import get_user_tickets

import io

def test_user_dashboard_redirect(client):
    
    response = client.get("/ticket/dashboard")

    # should redirect to login
    assert response.status_code == 302
    
def test_create_ticket(client):
    
    # simulate logged-in user
    with client.session_transaction() as sess:
        sess["user_id"] = 6
        sess["name"] = "adiiti"

    data = {
        "title": "Test Ticket",
        "category": "Software",
        "subcategory": "Installation",
        "description": "Testing ticket creation",
        "priority": "High"
    }

    response = client.post("/ticket/create", data=data)

    # after creation → redirect to dashboard
    assert response.status_code == 302
    


def test_create_ticket_with_file(client):

    with client.session_transaction() as sess:
        sess["user_id"] = 6
        sess["name"] = "adiiti"

    data = {
        "title": "File Upload Ticket",
        "category": "Hardware",
        "subcategory": "Mouse",
        "description": "Mouse not working",
        "priority": "High",
        "attachments": (io.BytesIO(b"dummy file content"), "test.txt")
    }

    response = client.post(
        "/ticket/create",
        data=data,
        content_type="multipart/form-data"
    )

    assert response.status_code == 302



def test_ticket_created_in_db(client):
    
    with client.session_transaction() as sess:
        sess["user_id"] = 6
        sess["name"] = "adiiti"

    data = {
        "title": "DB Test Ticket",
        "category": "Software",
        "subcategory": "Bug",
        "description": "Check DB insert",
        "priority": "High"
    }

    client.post("/ticket/create", data=data)

    tickets = get_user_tickets(6)

    # check latest ticket exists
    assert any(t["title"] == "DB Test Ticket" for t in tickets)


def test_technician_dashboard_only_assigned(client):
    
    # login as technician (example: id=2 → Hardware)
    with client.session_transaction() as sess:
        sess["user_id"] = 2
        sess["role"] = "technician"

    response = client.get("/technician/dashboard")

    assert response.status_code == 200

    # OPTIONAL: check content (depends on template)
    assert b"Tickets" in response.data

def test_technician_dashboard_unauthorized(client):
    
    # login as normal user
    with client.session_transaction() as sess:
        sess["user_id"] = 6
        sess["role"] = "user"

    response = client.get("/technician/dashboard")

    # should redirect
    assert response.status_code == 302
    
    
from app.services.ticket_service import create_ticket_with_ai
from app.models.ticket_model import get_technician_tickets

def test_ticket_assignment_by_category(client):

    data = {
        "user_id": 6,
        "title": "Network Issue Test",
        "category": "Networking",
        "subcategory": "WiFi",
        "description": "Internet not working",
        "priority": "High",
        "attachments": ""
    }

    ticket = create_ticket_with_ai(data)

    assigned_to = ticket["assigned_to"]

    tickets = get_technician_tickets(assigned_to)

    # check if ticket exists
    assert any(t["title"] == "Network Issue Test" for t in tickets)


def test_wrong_technician_cannot_see_ticket(client):

    with client.session_transaction() as sess:
        sess["user_id"] = 2   # Hardware technician
        sess["role"] = "technician"

    response = client.get("/technician/dashboard")

    # Networking ticket should NOT appear
    assert b"Network Issue Test" not in response.data


@pytest.fixture
def app():
    app = create_app()
    app.config["TESTING"] = True
    app.config["SECRET_KEY"] = "testkey"
    return app


@pytest.fixture
def client(app):
    return app.test_client()