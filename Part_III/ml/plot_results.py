from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

base = Path(__file__).resolve().parents[1]
outputs = base / "ml" / "outputs"
figures = base / "figures"
figures.mkdir(exist_ok=True)

evaluation = pd.read_csv(outputs / "cluster_evaluation.csv")
summary = pd.read_csv(outputs / "cluster_summary.csv")

fig, ax = plt.subplots(figsize=(7, 4))
ax.plot(
    evaluation["k"], evaluation["silhouette_score"],
    marker="o", color="#2563eb"
)
ax.set(
    title="K-means Model Selection",
    xlabel="Number of clusters (k)",
    ylabel="Silhouette score",
    xticks=evaluation["k"]
)
ax.set_ylim(bottom=0)
ax.grid(alpha=0.25)
fig.text(
    0.5, 0.02,
    "30 unique synthetic texts; scores near zero indicate weak separation.",
    ha="center", fontsize=9
)
fig.tight_layout(rect=(0, 0.06, 1, 1))
fig.savefig(figures / "model_selection.png", dpi=200)
plt.close(fig)

fig, ax = plt.subplots(figsize=(7, 4))
bars = ax.bar(
    summary["Cluster"].astype(str),
    summary["UniqueTextCount"],
    color="#0f766e"
)
ax.bar_label(bars, padding=3)
ax.set(
    title="Cluster Sizes: Unique Synthetic Texts",
    xlabel="Cluster ID",
    ylabel="Number of unique texts"
)
ax.set_ylim(0, summary["UniqueTextCount"].max() + 2)
ax.yaxis.set_major_locator(plt.MaxNLocator(integer=True))
fig.text(
    0.5, 0.02,
    "Illustrative corpus only; counts do not measure real guest prevalence.",
    ha="center", fontsize=9
)
fig.tight_layout(rect=(0, 0.06, 1, 1))
fig.savefig(figures / "cluster_sizes.png", dpi=200)
plt.close(fig)

print("Saved figures to:", figures)
