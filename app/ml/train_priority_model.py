import pandas as pd
import pickle
import os


# RandomForestClassifier algorithm to train the model on the give data set


from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.ensemble import RandomForestClassifier

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DATA_PATH = os.path.join(BASE_DIR, "priority_data.csv")
MODEL_DIR = os.path.join(BASE_DIR, "..", "models")

os.makedirs(MODEL_DIR, exist_ok=True)

MODEL_PATH = os.path.join(MODEL_DIR, "priority_model.pkl")
VECT_PATH = os.path.join(MODEL_DIR, "priority_vectorizer.pkl")

# Load data
data = pd.read_csv(DATA_PATH)

X = data["text"]
y = data["priority"]

# Vectorization
vectorizer = TfidfVectorizer(
    stop_words="english",
    ngram_range=(1,2),
    max_features=3000
)

X_vec = vectorizer.fit_transform(X)

# Random Forest Model
model = RandomForestClassifier(n_estimators=100)
model.fit(X_vec, y)

# Save model
with open(MODEL_PATH, "wb") as f:
    pickle.dump(model, f)

with open(VECT_PATH, "wb") as f:
    pickle.dump(vectorizer, f)

print("✅ Priority model trained successfully")