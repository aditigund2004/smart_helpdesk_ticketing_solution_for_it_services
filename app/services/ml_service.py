from pyexpat import model
import pickle
import os


BASE_DIR = os.path.dirname(os.path.abspath(__file__))

MODEL_PATH = os.path.join(BASE_DIR, "..", "models", "ticket_ml_model.pkl")
VECT_PATH = os.path.join(BASE_DIR, "..", "models", "vectorizer.pkl")


model = None
vectorizer = None
# Load model
try:
    with open(MODEL_PATH, "rb") as f:
        model = pickle.load(f)

    with open(VECT_PATH, "rb") as f:
        vectorizer = pickle.load(f)

except Exception as e:
    print("❌ Model Load Error:", e)
    model = None
    vectorizer = None
    
    
def predict_category(text):
    
    if not model or not vectorizer:
        return "General"

    try:
        vec = vectorizer.transform([text])
        prediction = model.predict(vec)[0]
        
        # Confidence score
        prob = model.predict_proba(vec).max()

        print(f"Prediction: {prediction}, Confidence: {prob}")

        return prediction

    except Exception as e:
        print("Prediction error:", e)
        return "General"    
    

def analyze_ticket_ml(text):
    if not model or not vectorizer:
        return {
            "answer": "AI service is currently unavailable.",
            "suggestions": ["Try again later", "Contact support"]
        }

    try:
        vec = vectorizer.transform([text])
        category = model.predict(vec)[0]

        responses = {
            "password": {
                "answer": "This looks like a login/password issue.",
                "suggestions": [
                    "Reset your password",
                    "Check caps lock",
                    "Clear browser cache"
                ]
            },
            "vpn": {
                "answer": "VPN connection issue detected.",
                "suggestions": [
                    "Reconnect VPN",
                    "Check internet",
                    "Restart VPN client"
                ]
            },
            "email": {
                "answer": "Email issue detected.",
                "suggestions": [
                    "Check email credentials",
                    "Verify mail server",
                    "Restart mail app"
                ]
            },
            "software": {
                "answer": "Software-related issue.",
                "suggestions": [
                    "Reinstall software",
                    "Check permissions",
                    "Update application"
                ]
            },
            "hardware": {
                "answer": "Hardware issue detected.",
                "suggestions": [
                    "Restart device",
                    "Check connections",
                    "Contact IT support"
                ]
            }
        }

        return responses.get(category, {
            "answer": "I'm not sure about this issue.",
            "suggestions": ["Create Ticket", "Contact Support"]
        })

    except Exception as e:
        print("❌ Prediction Error:", e)
        return {
            "answer": "Something went wrong.",
            "suggestions": []
        }