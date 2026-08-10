from app.services.sla_service import calculate_sla_times
from datetime import datetime

def test_sla_high_priority():

    now = datetime.now()

    first_response, resolution = calculate_sla_times("High")

    # resolution should be within ~2 hours
    diff = resolution - now

    assert diff.total_seconds() <= 2 * 60 * 60 + 5  # buffer
    
    
def test_sla_medium_priority():
    
    now = datetime.now()

    _, resolution = calculate_sla_times("Medium")

    diff = resolution - now

    assert diff.total_seconds() <= 6 * 60 * 60 + 5
    
    
    
def test_sla_low_priority():
    
    now = datetime.now()

    _, resolution = calculate_sla_times("Low")

    diff = resolution - now

    assert diff.total_seconds() <= 8 * 60 * 60 + 5