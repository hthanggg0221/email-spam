import html
import re
import unicodedata
from pathlib import Path

from sklearn.feature_extraction.text import CountVectorizer
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline


ROOT = Path(__file__).resolve().parent.parent
MODEL_PATH = ROOT / "artifacts" / "model.joblib"
DATA_PATH = ROOT / "data" / "phishing-email-dataset.zip"
LABELS = ("ham", "spam")
TOKEN_PATTERN = r"(?u)\b\w\w+\b"
URL = re.compile(r"\b(?:https?://|www\.)[^\s<>]+", flags=re.IGNORECASE)


def normalize_text(text: str) -> str:
    text = unicodedata.normalize("NFKC", html.unescape(text)).lower()
    return " ".join(URL.sub(" urltoken ", text).split())


def make_pipeline() -> Pipeline:
    return Pipeline([
        ("counts", CountVectorizer(preprocessor=normalize_text,
                                   token_pattern=TOKEN_PATTERN, min_df=2)),
        ("classifier", MultinomialNB(alpha=1.0)),
    ])
