import pandas as pd
import pickle
import os


# LogisticRegression for prediction and classification

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DATA_PATH = os.path.join(BASE_DIR, "training_data.csv")
MODEL_DIR = os.path.join(BASE_DIR, "..", "models")

os.makedirs(MODEL_DIR, exist_ok=True)

MODEL_PATH = os.path.join(MODEL_DIR, "ticket_ml_model.pkl")
VECT_PATH = os.path.join(MODEL_DIR, "vectorizer.pkl")

# Load dataset
data = pd.read_csv(DATA_PATH)

X = data["text"]
y = data["category"]

# TF-IDF Vectorization
vectorizer = TfidfVectorizer(
    stop_words="english",
    ngram_range=(1,2),   # bigrams for better understanding
    max_features=5000
)

X_vec = vectorizer.fit_transform(X)

# Logistic Regression Model
model = LogisticRegression(max_iter=200)
model.fit(X_vec, y)

# Save model
with open(MODEL_PATH, "wb") as f:
    pickle.dump(model, f)

with open(VECT_PATH, "wb") as f:
    pickle.dump(vectorizer, f)

print("✅ Logistic Regression model trained and saved successfully")