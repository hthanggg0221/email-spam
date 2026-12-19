from pathlib import Path

import joblib
from flask import Flask, jsonify, request
from werkzeug.exceptions import RequestEntityTooLarge

from .model import LABELS, MODEL_PATH


MAX_TEXT_LENGTH = 50_000
MAX_REPETITIONS = 50


def create_app(model_path: Path = MODEL_PATH) -> Flask:
    app = Flask(__name__)
    app.config.update(MAX_CONTENT_LENGTH=512 * 1024,
                      TRUSTED_HOSTS=["127.0.0.1", "localhost"])
    app.json.ensure_ascii = False
    pipeline = joblib.load(model_path) if model_path.is_file() else None

    def read_body():
        if pipeline is None:
            return None, (jsonify(error="Chưa có mô hình. Hãy huấn luyện và khởi động lại API."), 503)
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return None, (jsonify(error="Yêu cầu phải là một đối tượng JSON."), 400)
        return data, None

    @app.errorhandler(RequestEntityTooLarge)
    def too_large(_error):
        return jsonify(error="Dữ liệu gửi lên vượt quá 512 KB."), 413

    @app.get("/health")
    def health():
        ready = pipeline is not None
        return jsonify(status="ok" if ready else "unavailable", model_loaded=ready), 200 if ready else 503

    @app.post("/predict")
    def predict():
        data, error = read_body()
        if error:
            return error
        text = data.get("text")
        if not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT_LENGTH:
            return jsonify(error="text phải chứa từ 1 đến 50.000 ký tự và có nội dung."), 400
        counts = pipeline["counts"].transform([text])
        probabilities = pipeline["classifier"].predict_proba(counts)[0]
        label = int(probabilities.argmax())
        confidence = float(probabilities[label])
        return jsonify(label=LABELS[label], is_spam=bool(label), prob=confidence,
                       confidence=confidence, spam_probability=float(probabilities[1]),
                       known_token_count=int(counts.sum()))

    @app.post("/analyze_word_frequency")
    def analyze_word_frequency():
        data, error = read_body()
        if error:
            return error
        target = data.get("target_word")
        repetitions = data.get("word_count", 20)
        base = data.get("base_text", "Hello, are you available for our meeting tomorrow?")
        if not isinstance(target, str) or not target.strip() or len(target) > 100:
            return jsonify(error="target_word phải chứa từ hoặc cụm từ dài tối đa 100 ký tự."), 400
        if type(repetitions) is not int or not 0 <= repetitions <= MAX_REPETITIONS:
            return jsonify(error="word_count phải là số nguyên từ 0 đến 50."), 400
        if not isinstance(base, str) or len(base) > MAX_TEXT_LENGTH:
            return jsonify(error="base_text phải là văn bản dài tối đa 50.000 ký tự."), 400

        analyzer = pipeline["counts"].build_analyzer()
        target_tokens = analyzer(target)
        if not target_tokens:
            return jsonify(error="Cụm từ cần có ít nhất một token dài từ hai ký tự."), 400
        vocabulary = pipeline["counts"].vocabulary_
        unknown = list(dict.fromkeys(token for token in target_tokens if token not in vocabulary))
        texts = [(f"{target.strip()} " * count + base).strip() for count in range(repetitions + 1)]
        scores = pipeline.predict_proba(texts)[:, 1]
        results = [
            {"n": n, "spam_probability": float(score), "confidence": float(score * 100),
             "text_preview": text[:120] + ("…" if len(text) > 120 else "")}
            for n, (text, score) in enumerate(zip(texts, scores))
        ]
        return jsonify(target_word=target.strip(), unknown_tokens=unknown, results=results)

    return app
