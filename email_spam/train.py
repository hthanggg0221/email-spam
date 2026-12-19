import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZipFile

import joblib
import matplotlib
import numpy as np
import pandas as pd
import sklearn
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS
from sklearn.metrics import ConfusionMatrixDisplay, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split

from .model import DATA_PATH, LABELS, MODEL_PATH, make_pipeline


matplotlib.use("Agg")
from matplotlib import pyplot as plt


def read_dataset(path: Path) -> pd.DataFrame:
    columns = ["text_combined", "label"]
    if path.suffix.lower() == ".zip":
        with ZipFile(path) as archive, archive.open("phishing_email.csv") as csv_file:
            return pd.read_csv(csv_file, usecols=columns)
    return pd.read_csv(path, usecols=columns)


def label_counts(labels) -> dict:
    counts = Counter(labels)
    return {name: counts[index] for index, name in enumerate(LABELS)}


def clean_dataset(raw: pd.DataFrame, analyzer) -> tuple[pd.DataFrame, dict]:
    def fingerprint(text: str) -> bytes | None:
        tokens = analyzer(text)
        if tokens:
            return hashlib.sha256(" ".join(tokens).encode("utf-8")).digest()
        return None

    rows = raw.dropna(subset=["text_combined"]).copy()
    if not rows["label"].isin([0, 1]).all():
        raise ValueError("Cột label phải chỉ chứa 0 (ham) và 1 (spam).")
    rows["key"] = rows["text_combined"].map(fingerprint)
    rows = rows.dropna(subset=["key"])
    conflicts = rows.groupby("key")["label"].transform("nunique").gt(1)
    consistent = rows.loc[~conflicts]
    cleaned = consistent.drop_duplicates(subset=["key"])
    audit = {
        "raw_rows": len(raw),
        "raw_by_label": label_counts(raw["label"]),
        "empty_or_no_tokens": len(raw) - len(rows),
        "conflicting_label_rows": int(conflicts.sum()),
        "duplicate_rows": len(consistent) - len(cleaned),
        "clean_by_label": label_counts(cleaned["label"]),
    }
    return cleaned, audit


def write_figures(cleaned, pipeline, matrix, out: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2), layout="constrained")
    colors = ["#155e75", "#b45309"]
    axes[0].bar(LABELS, list(label_counts(cleaned["label"]).values()), color=colors)
    axes[0].set(title="Phân bố nhãn sau khi làm sạch", ylabel="Số email")
    for label, color in enumerate(colors):
        lengths = cleaned.loc[cleaned["label"].eq(label), "text_combined"].str.len()
        axes[1].hist(np.log10(lengths + 1), bins=np.arange(0, 6.25, 0.25),
                     density=True, alpha=0.55, label=LABELS[label], color=color)
    axes[1].set(title="Độ dài theo nhãn", xlabel="log₁₀(số ký tự + 1)", ylabel="Mật độ")
    axes[1].legend()
    fig.savefig(out / "dataset.png", dpi=150)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(10, 4.6), layout="constrained")
    terms = pipeline["counts"].get_feature_names_out()
    visible = np.array([word.isalpha() and word not in ENGLISH_STOP_WORDS for word in terms])
    for label, (axis, color) in enumerate(zip(axes, colors)):
        counts = pipeline["classifier"].feature_count_[label][visible]
        top = np.argsort(counts)[-10:]
        axis.barh(terms[visible][top], counts[top], color=color)
        axis.set(title=f"Từ thường gặp trong tập train · {LABELS[label]}", xlabel="Số lần xuất hiện")
    fig.savefig(out / "top_words.png", dpi=150)
    plt.close(fig)

    fig, axis = plt.subplots(figsize=(5.5, 4.8), layout="constrained")
    ConfusionMatrixDisplay(matrix, display_labels=LABELS).plot(
        ax=axis, cmap="Blues", colorbar=False, values_format="d"
    )
    axis.set(title="Ma trận nhầm lẫn trên tập test", xlabel="Dự đoán", ylabel="Nhãn thực tế")
    fig.savefig(out / "confusion_matrix.png", dpi=150)
    plt.close(fig)


def train(dataset: Path, out: Path) -> dict:
    raw = read_dataset(dataset)
    pipeline = make_pipeline()
    cleaned, audit = clean_dataset(raw, pipeline["counts"].build_analyzer())
    train_rows, test_rows = train_test_split(
        cleaned, test_size=0.2, random_state=42, stratify=cleaned["label"]
    )
    pipeline.fit(train_rows["text_combined"], train_rows["label"])
    predicted = pipeline.predict(test_rows["text_combined"])
    matrix = confusion_matrix(test_rows["label"], predicted, labels=[0, 1])
    report = classification_report(test_rows["label"], predicted, labels=[0, 1],
                                   target_names=LABELS, output_dict=True, zero_division=0)
    majority = train_rows["label"].mode().iloc[0]
    metrics = {
        "dataset": {"file": dataset.name, "sha256": file_hash(dataset), **audit},
        "split": {"seed": 42, "test_size": 0.2, "train": label_counts(train_rows["label"]),
                  "test": label_counts(test_rows["label"])},
        "model": {"algorithm": "MultinomialNB", "alpha": 1.0, "min_df": 2,
                  "vocabulary_size": len(pipeline["counts"].vocabulary_),
                  "scikit_learn": sklearn.__version__},
        "majority_baseline_accuracy": float(test_rows["label"].eq(majority).mean()),
        "confusion_matrix": matrix.tolist(),
        "classification_report": report,
    }
    out.mkdir(parents=True, exist_ok=True)
    write_figures(cleaned, pipeline, matrix, out)
    with NamedTemporaryFile(dir=out, suffix=".joblib", delete=False) as temporary:
        temporary_path = Path(temporary.name)
    try:
        joblib.dump(pipeline, temporary_path, compress=3)
        temporary_path.replace(out / MODEL_PATH.name)
    finally:
        temporary_path.unlink(missing_ok=True)
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    return metrics


def file_hash(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description="Train the email spam classifier.")
    parser.add_argument("--data", type=Path, default=DATA_PATH)
    parser.add_argument("--out", type=Path, default=MODEL_PATH.parent)
    args = parser.parse_args()
    if not args.data.is_file():
        parser.error(f"Dataset not found: {args.data}. See README.md for the Kaggle download.")
    metrics = train(args.data, args.out)
    report = metrics["classification_report"]
    print(f"Accuracy: {report['accuracy']:.2%} | Spam F1: {report['spam']['f1-score']:.2%}")
    print(f"Model, metrics and figures: {args.out.resolve()}")


if __name__ == "__main__":
    main()
