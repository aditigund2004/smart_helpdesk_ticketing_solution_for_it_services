import pytest
from datetime import datetime, timedelta
from app.services.ticket_service import create_ticket_with_ai
from app.services.ticket_service import is_sla_breached


def test_create_ticket_with_ai(mocker):

    # 🔥 MOCK ALL DEPENDENCIES

    mocker.patch(
        "app.services.ticket_service.predict_category",
        return_value="Hardware"
    )

    mocker.patch(
        "app.services.ticket_service.predict_priority",
        return_value="High"
    )

    mocker.patch(
        "app.services.ticket_service.get_technician_by_category_priority",
        return_value=2
    )

    mocker.patch(
        "app.services.ticket_service.calculate_sla_times",
        return_value=(datetime.now(), datetime.now())
    )

    mock_create = mocker.patch(
        "app.services.ticket_service.create_ticket"
    )

    # ✅ INPUT DATA
    data = {
        "user_id": 1,
        "title": "Mouse issue",
        "category": None,
        "subcategory": None,
        "description": "mouse not working",
        "priority": None,
        "attachments": ""
    }

    result = create_ticket_with_ai(data)

    # ✅ ASSERTIONS
    assert result["category"] == "Hardware"
    assert result["priority"] == "High"
    assert result["assigned_to"] == 2
    assert "ticket_number" in result

    # ensure DB function called
    mock_create.assert_called_once()
    
    
def test_manual_category_not_overwritten(mocker):
    
    mocker.patch("app.services.ticket_service.predict_category", return_value="Hardware")
    mocker.patch("app.services.ticket_service.predict_priority", return_value="High")
    mocker.patch("app.services.ticket_service.get_technician_by_category_priority", return_value=1)
    mocker.patch("app.services.ticket_service.calculate_sla_times", return_value=(datetime.now(), datetime.now()))
    mocker.patch("app.services.ticket_service.create_ticket")

    data = {
        "user_id": 1,
        "title": "Test",
        "category": "Software",   # 👈 already given
        "subcategory": None,
        "description": "install app",
        "priority": "Low",
        "attachments": ""
    }

    result = create_ticket_with_ai(data)

    assert result["category"] == "Software"  # should NOT change
    

def test_sla_fields_present(mocker):
    
    now = datetime.now()

    mocker.patch("app.services.ticket_service.predict_category", return_value="Software")
    mocker.patch("app.services.ticket_service.predict_priority", return_value="Medium")
    mocker.patch("app.services.ticket_service.get_technician_by_category_priority", return_value=1)
    mocker.patch("app.services.ticket_service.calculate_sla_times", return_value=(now, now))
    mocker.patch("app.services.ticket_service.create_ticket")

    data = {
        "user_id": 1,
        "title": "Test",
        "category": None,
        "subcategory": None,
        "description": "slow system",
        "priority": None,
        "attachments": ""
    }

    result = create_ticket_with_ai(data)

    assert "first_response_due" in result
    assert "resolution_due" in result
    
    
def test_sla_breached():
    
    ticket = {
        "status": "Open",
        "resolution_due": datetime.now() - timedelta(hours=1)
    }

    assert is_sla_breached(ticket) is True
    
    
def test_sla_not_breached():
    
    ticket = {
        "status": "Open",
        "resolution_due": datetime.now() + timedelta(hours=1)
    }

    assert is_sla_breached(ticket) is False