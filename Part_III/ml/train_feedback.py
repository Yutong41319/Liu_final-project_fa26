from pathlib import Path
import json
import platform

import joblib
import pandas as pd
import sklearn
from sklearn.cluster import KMeans
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import silhouette_score

BASE = Path(__file__).resolve().parents[1]
OUT = BASE / "ml" / "outputs"
OUT.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(BASE / "data" / "feedback_corpus.csv")
required = ["FeedbackID", "Text", "Source", "RelativePath"]
if not set(required).issubset(df.columns):
    raise ValueError("Required CSV columns are missing.")
if df[required].isna().any().any():
    raise ValueError("Missing values found.")
if df["FeedbackID"].duplicated().any():
    raise ValueError("Duplicate feedback IDs found.")

df["Text"] = df["Text"].str.strip()
if df["Text"].eq("").any():
    raise ValueError("Empty feedback text found.")

# Normalize only for duplicate detection; retain original text and IDs.
df["TextKey"] = df["Text"].str.lower().str.replace(
    r"\s+", " ", regex=True
)
unique = df.drop_duplicates("TextKey").copy()
unique[required].to_csv(OUT / "training_unique.csv", index=False)

vectorizer = TfidfVectorizer(
    stop_words="english",
    lowercase=True,
    ngram_range=(1, 2),
    min_df=1,
    max_df=0.9,
    sublinear_tf=True
)
X = vectorizer.fit_transform(unique["Text"])

if (X.getnnz(axis=1) == 0).any():
    raise ValueError("At least one text has no usable features.")

models = {}
scores = []

for k in range(2, min(6, len(unique) - 1) + 1):
    model = KMeans(n_clusters=k, random_state=42, n_init=20)
    labels = model.fit_predict(X)
    score = silhouette_score(X, labels, metric="euclidean")
    models[k] = model
    scores.append({
        "k": k,
        "silhouette_score": float(score),
        "inertia": float(model.inertia_),
        "smallest_cluster": int(pd.Series(labels).value_counts().min())
    })

evaluation = pd.DataFrame(scores)
evaluation.to_csv(OUT / "cluster_evaluation.csv", index=False)

best_k = int(
    evaluation.sort_values(
        ["silhouette_score", "k"], ascending=[False, True]
    ).iloc[0]["k"]
)
model = models[best_k]
unique["Cluster"] = model.labels_

# Preserve all 40 IDs, including records with duplicated text.
df["Cluster"] = model.predict(vectorizer.transform(df["Text"]))
df.drop(columns="TextKey").to_csv(
    OUT / "feedback_clusters.csv", index=False
)

terms = vectorizer.get_feature_names_out()
summaries = []

for cluster in range(best_k):
    top_indices = model.cluster_centers_[cluster].argsort()[-8:][::-1]
    examples = unique.loc[
        unique["Cluster"] == cluster, ["FeedbackID", "Text"]
    ]
    summaries.append({
        "Cluster": cluster,
        "UniqueTextCount": len(examples),
        "TopTerms": ", ".join(terms[top_indices]),
        "Example": examples.iloc[0]["Text"]
    })

summary = pd.DataFrame(summaries)
summary.to_csv(OUT / "cluster_summary.csv", index=False)

joblib.dump(
    {"vectorizer": vectorizer, "model": model},
    OUT / "feedback_clustering.joblib"
)

metadata = {
    "python": platform.python_version(),
    "scikit_learn": sklearn.__version__,
    "pandas": pd.__version__,
    "input_records": len(df),
    "unique_training_texts": len(unique),
    "feature_count": X.shape[1],
    "selected_k": best_k,
    "random_state": 42,
    "n_init": 20,
    "selection": "Highest silhouette score among k=2..6",
    "limitations": [
        "Small synthetic dataset; exploratory coursework demonstration.",
        "Silhouette is an internal metric, not predictive accuracy.",
        "Model selection and scoring use the same unique-text dataset.",
        "Clusters require human interpretation and may mix topics.",
        "Record counts do not represent real guest opinion prevalence."
    ]
}
(OUT / "model_metadata.json").write_text(
    json.dumps(metadata, indent=2), encoding="utf-8"
)

print(f"Input records: {len(df)}")
print(f"Unique training texts: {len(unique)}")
print(f"TF-IDF features: {X.shape[1]}")
print("\nCandidate models:")
print(evaluation.to_string(index=False))
print(f"\nSelected k: {best_k}")
print("\nCluster summary:")
print(summary.to_string(index=False))
print(f"\nSaved outputs to: {OUT}")
