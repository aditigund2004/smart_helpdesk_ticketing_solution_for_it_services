import pickle
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

MODEL_PATH = os.path.join(BASE_DIR, "..", "models", "priority_model.pkl")
VECT_PATH = os.path.join(BASE_DIR, "..", "models", "priority_vectorizer.pkl")

model = None
vectorizer = None

try:
    with open(MODEL_PATH, "rb") as f:
        model = pickle.load(f)

    with open(VECT_PATH, "rb") as f:
        vectorizer = pickle.load(f)

except Exception as e:
    print("Priority model load error:", e)


def predict_priority(text):

    if not model or not vectorizer:
        return "Medium"   # default fallback

    try:
        vec = vectorizer.transform([text])
        prediction = model.predict(vec)[0]

        return prediction

    except Exception as e:
        print("Priority prediction error:", e)
        return "Medium"