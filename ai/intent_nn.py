"""Module IV: Simple TensorFlow Multi-Layer Perceptron (MLP) Intent Classifier."""

from __future__ import annotations

import json
import os
import pickle
from pathlib import Path
from typing import Any

# Reduce TensorFlow startup log noise for clean console output
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import FeatureUnion
import tensorflow as tf


def build_vectorizer() -> FeatureUnion:
    """Combine word n-grams and character n-grams for robust typo & phrasing generalization."""
    return FeatureUnion(
        [
            ("word", TfidfVectorizer(ngram_range=(1, 2), lowercase=True, sublinear_tf=True)),
            ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), lowercase=True, sublinear_tf=True)),
        ]
    )


class IntentClassifier:
    """
    Clean, lightweight Neural Network (TF-IDF -> Dense(64) -> Dropout -> Dense(32) -> Softmax).
    Designed so B.Tech CSE students and faculty can inspect and retrain it in seconds.
    """

    def __init__(self, artifacts_dir: Path) -> None:
        self.artifacts_dir = artifacts_dir
        self.model_path = artifacts_dir / "intent_mlp.keras"
        self.vectorizer_path = artifacts_dir / "tfidf_vectorizer.pkl"
        self.labels_path = artifacts_dir / "labels.json"

        self.vectorizer: FeatureUnion | None = None
        self.model: tf.keras.Model | None = None
        self.labels: list[str] = []
        self.last_metrics: dict[str, Any] = {}

    def train(self, intents: list[dict[str, Any]], epochs: int = 90) -> dict[str, Any]:
        """Train the TensorFlow MLP classifier on the current intents JSON."""
        texts: list[str] = []
        y_indices: list[int] = []
        labels: list[str] = []

        for intent in intents:
            patterns = [p.strip() for p in intent.get("patterns", []) if p.strip()]
            if not patterns:
                continue
            tag = intent["tag"]
            if tag not in labels:
                labels.append(tag)
            idx = labels.index(tag)
            for pattern in patterns:
                texts.append(pattern.lower())
                y_indices.append(idx)

        if len(labels) < 2:
            raise ValueError("Need at least 2 intents with patterns to train the classifier.")

        self.labels = labels
        self.vectorizer = build_vectorizer()
        X = self.vectorizer.fit_transform(texts).toarray().astype("float32")
        y = np.array(y_indices, dtype="int32")

        # Shuffle training samples reproducibly
        rng = np.random.default_rng(42)
        perm = rng.permutation(len(X))
        X, y = X[perm], y[perm]

        tf.keras.backend.clear_session()
        model = tf.keras.Sequential(
            [
                tf.keras.layers.Input(shape=(X.shape[1],)),
                tf.keras.layers.Dense(64, activation="relu"),
                tf.keras.layers.Dropout(0.3),
                tf.keras.layers.Dense(32, activation="relu"),
                tf.keras.layers.Dense(len(labels), activation="softmax"),
            ]
        )
        model.compile(
            optimizer=tf.keras.optimizers.Adam(learning_rate=0.008),
            loss="sparse_categorical_crossentropy",
            metrics=["accuracy"],
        )

        history = model.fit(
            X,
            y,
            epochs=epochs,
            batch_size=min(16, len(X)),
            verbose=0,
        )
        self.model = model

        final_acc = float(history.history["accuracy"][-1])
        final_loss = float(history.history["loss"][-1])
        self.last_metrics = {
            "num_intents": len(labels),
            "num_samples": len(texts),
            "vocab_size": int(X.shape[1]),
            "epochs": epochs,
            "train_accuracy": round(final_acc * 100, 2),
            "train_loss": round(final_loss, 4),
        }
        self._save_artifacts()
        return self.last_metrics

    def _save_artifacts(self) -> None:
        self.artifacts_dir.mkdir(parents=True, exist_ok=True)
        if self.model is not None:
            self.model.save(self.model_path)
        with open(self.vectorizer_path, "wb") as f:
            pickle.dump(self.vectorizer, f)
        with open(self.labels_path, "w", encoding="utf-8") as f:
            json.dump({"labels": self.labels, "metrics": self.last_metrics}, f, indent=2)

    def load_or_train(self, intents: list[dict[str, Any]]) -> dict[str, Any]:
        """Load saved model artifacts if present and matching; otherwise train fresh."""
        if (
            self.model_path.exists()
            and self.vectorizer_path.exists()
            and self.labels_path.exists()
        ):
            try:
                with open(self.labels_path, "r", encoding="utf-8") as f:
                    meta = json.load(f)
                saved_labels = meta.get("labels", [])
                current_labels = [
                    i["tag"] for i in intents if any(p.strip() for p in i.get("patterns", []))
                ]
                if saved_labels == current_labels:
                    self.model = tf.keras.models.load_model(self.model_path)
                    with open(self.vectorizer_path, "rb") as f:
                        self.vectorizer = pickle.load(f)
                    self.labels = saved_labels
                    self.last_metrics = meta.get("metrics", {})
                    return self.last_metrics
            except Exception:
                pass

        return self.train(intents)

    def predict(self, query: str) -> list[tuple[str, float]]:
        """Return intents ranked by Neural Network softmax probability."""
        if self.model is None or self.vectorizer is None:
            raise RuntimeError("IntentClassifier is not trained or loaded yet.")

        # Check word-level TF-IDF first: if zero known words match, treat as OOV
        word_tfidf = self.vectorizer.transformer_list[0][1]
        if float(word_tfidf.transform([query.lower()]).sum()) == 0.0:
            return [(lbl, 0.0) for lbl in self.labels]

        vec = self.vectorizer.transform([query.lower()]).toarray().astype("float32")
        if float(np.sum(vec)) == 0.0:
            return [(lbl, 0.0) for lbl in self.labels]

        probs = self.model.predict(vec, verbose=0)[0]
        ranked = sorted(
            [(self.labels[i], float(probs[i])) for i in range(len(self.labels))],
            key=lambda x: x[1],
            reverse=True,
        )
        return ranked
