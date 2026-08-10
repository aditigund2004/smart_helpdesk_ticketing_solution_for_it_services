from datetime import datetime
import uuid
from app.models.ticket_model import create_ticket, get_technician_by_category_priority
from app.services.ml_service import predict_category
from app.services.sla_service import calculate_sla_times
from app.services.priority_service import predict_priority

def create_ticket_with_ai(data):
    
    description = data["description"]

    predicted_category = predict_category(description)
    predicted_priority = predict_priority(description)

    if not data.get("category"):
        data["category"] = predicted_category
        
    # Priority
    if not data.get("priority"):
       data["priority"] = predicted_priority

    # GET technician
    technician_id = get_technician_by_category_priority(
        data["category"],
        data["priority"]
    )
    
    first_response, resolution = calculate_sla_times(data["priority"])

    data["first_response_due"] = first_response
    
    data["resolution_due"] = resolution
    
    
    data["assigned_to"] = technician_id

    data["ticket_number"] = "TCK-" + str(uuid.uuid4())[:8]
    
    data["created_at"] = datetime.now()

    create_ticket(data)

    return data

def is_sla_breached(ticket):

    if ticket["status"] == "Resolved":
        return False

    if ticket["resolution_due"] and datetime.now() > ticket["resolution_due"]:
        return True

    return False

