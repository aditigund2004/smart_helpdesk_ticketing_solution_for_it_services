import pandas as pd
import pickle
import os

from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score

# LogisticRegression for prediction and classification

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DATA_PATH = os.path.join(BASE_DIR, "training_data.csv")
MODEL_DIR = os.path.join(BASE_DIR, "..", "models")

os.makedirs(MODEL_DIR, exist_ok=True)

MODEL_PATH = os.path.join(MODEL_DIR, "ticket_ml_model.pkl")
VECT_PATH = os.path.join(MODEL_DIR, "vectorizer.pkl")



model = LogisticRegression(max_iter=200)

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

# X_vec = vectorizer.fit_transform(X)

# # Logistic Regression Model
# model = LogisticRegression(max_iter=200)
# model.fit(X_vec, y)


X_train, X_test, y_train, y_test = train_test_split(
    X, y,
    test_size=0.2,
    random_state=42,
    stratify=y
)

X_train_vec = vectorizer.fit_transform(X_train)
X_test_vec = vectorizer.transform(X_test)

model = LogisticRegression(max_iter=200)
model.fit(X_train_vec, y_train)

y_pred = model.predict(X_test_vec)

accuracy = accuracy_score(y_test, y_pred)
precision = precision_score(y_test, y_pred, average="weighted", zero_division=0)
recall = recall_score(y_test, y_pred, average="weighted", zero_division=0)
f1 = f1_score(y_test, y_pred, average="weighted", zero_division=0)

print("\n===== ML MODEL PERFORMANCE =====")
print(f"Accuracy : {accuracy:.2%}")
print(f"Precision: {precision:.2%}")
print(f"Recall   : {recall:.2%}")
print(f"F1 Score : {f1:.2%}")


# Save model 
with open(MODEL_PATH, "wb") as f:
    pickle.dump(model, f)

with open(VECT_PATH, "wb") as f:
    pickle.dump(vectorizer, f)

print("✅ Logistic Regression model trained and saved successfully")