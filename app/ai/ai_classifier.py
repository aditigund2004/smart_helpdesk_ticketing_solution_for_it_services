def detect_intent(query):
    
    query = query.lower()
    
    if "ticket" in query:
            return "ticket"
    elif "login" in query:
        return "auth"
    elif "priority" in query:
        return "priority"
    else:
        return "general"

    hardware_keywords = [
        "laptop", "screen", "keyboard", "mouse",
        "battery", "display", "fan", "monitor"
    ]

    software_keywords = [
        "install", "software", "application",
        "program", "update", "crash", "bug"
    ]

    network_keywords = [
        "wifi", "network", "internet",
        "lan", "vpn", "connection", "router"
    ]

    access_keywords = [
        "login", "password", "access",
        "account", "permission", "otp"
    ]

    for word in hardware_keywords:
        if word in query:
            return "Hardware"

    for word in software_keywords:
        if word in query:
            return "Software"

    for word in network_keywords:
        if word in query:
            return "Network"

    for word in access_keywords:
        if word in query:
            return "Access / Login"

    return "General"