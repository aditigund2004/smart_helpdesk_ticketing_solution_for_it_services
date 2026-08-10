user_memory = {}

def save_message(user_id, message):
    if user_id not in user_memory:
        user_memory[user_id] = []
    user_memory[user_id].append(message)

def get_memory(user_id):
    return user_memory.get(user_id, [])