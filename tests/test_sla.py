from datetime import datetime, timedelta
from app.services.sla_service import calculate_sla_times
from app.services.ticket_service import is_sla_breached


def test_sla_high_priority():
    first, resolution = calculate_sla_times("High")

    assert (resolution - datetime.now()).total_seconds() <= 2 * 3600


def test_sla_medium_priority():
    first, resolution = calculate_sla_times("Medium")

    assert (resolution - datetime.now()).total_seconds() <= 6 * 3600


def test_sla_low_priority():
    first, resolution = calculate_sla_times("Low")

    assert (resolution - datetime.now()).total_seconds() <= 8 * 3600


def test_sla_breach_detection():
    
    ticket = {
        "status": "Open",
        "resolution_due": datetime.now() - timedelta(hours=1)  # past time
    }

    assert is_sla_breached(ticket) is True