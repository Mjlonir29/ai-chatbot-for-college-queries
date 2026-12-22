"""Module IV: Simple TensorFlow Multi-Layer Perceptron (MLP) Intent Classifier."""

from __future__ import annotations

import json
import os
import pickle
import threading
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


def _extract_dataset(intents: list[dict[str, Any]]) -> tuple[list[str], list[int], list[str]]:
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
    return texts, y_indices, labels


def _split_train_val(intents: list[dict[str, Any]]) -> tuple[list[str], list[int], list[str], list[int], list[str]]:
    """Create a deterministic out-of-sample holdout split for accuracy-guard evaluation."""
    labels: list[str] = []
    train_texts: list[str] = []
    train_y: list[int] = []
    val_texts: list[str] = []
    val_y: list[int] = []

    for intent in intents:
        patterns = [p.strip() for p in intent.get("patterns", []) if p.strip()]
        if not patterns:
            continue
        tag = intent["tag"]
        if tag not in labels:
            labels.append(tag)
        idx = labels.index(tag)
        if len(patterns) >= 3:
            val_count = max(1, len(patterns) // 5)
            # Hold out deterministic evenly-spaced items
            val_positions = {len(patterns) - 1 - i * 2 for i in range(val_count) if len(patterns) - 1 - i * 2 >= 1}
            for i, pattern in enumerate(patterns):
                if i in val_positions:
                    val_texts.append(pattern.lower())
                    val_y.append(idx)
                else:
                    train_texts.append(pattern.lower())
                    train_y.append(idx)
        else:
            for pattern in patterns:
                train_texts.append(pattern.lower())
                train_y.append(idx)

    return train_texts, train_y, val_texts, val_y, labels


def _fit_mlp(
    texts: list[str],
    y_indices: list[int],
    num_classes: int,
    epochs: int,
) -> tuple[FeatureUnion, tf.keras.Model, float, float]:
    vectorizer = build_vectorizer()
    X = vectorizer.fit_transform(texts).toarray().astype("float32")
    y = np.array(y_indices, dtype="int32")

    rng = np.random.default_rng(42)
    perm = rng.permutation(len(X))
    X, y = X[perm], y[perm]

    tf.keras.backend.clear_session()
    model = tf.keras.Sequential(
        [
            tf.keras.layers.Input(shape=(X.shape[1],)),
            tf.keras.layers.Dense(128, activation="relu"),
            tf.keras.layers.Dropout(0.2),
            tf.keras.layers.Dense(num_classes, activation="softmax"),
        ]
    )
    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=0.01),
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
    final_acc = float(history.history["accuracy"][-1])
    final_loss = float(history.history["loss"][-1])
    return vectorizer, model, final_acc, final_loss


def _eval_accuracy(
    model: tf.keras.Model | None,
    vectorizer: FeatureUnion | None,
    model_labels: list[str],
    target_labels: list[str],
    val_texts: list[str],
    val_y: list[int],
) -> float:
    if not val_texts or model is None or vectorizer is None or not model_labels:
        return 0.0
    X_val = vectorizer.transform(val_texts).toarray().astype("float32")
    probs = model.predict(X_val, verbose=0)
    correct = 0
    for i, true_idx in enumerate(val_y):
        pred_tag = model_labels[int(np.argmax(probs[i]))]
        if pred_tag == target_labels[true_idx]:
            correct += 1
    return round((correct / len(val_texts)) * 100.0, 2)


class IntentClassifier:
    """
    Thread-safe TensorFlow Neural Network (TF-IDF -> Dense(128) -> Dropout -> Softmax)
    supporting autonomous accuracy-guarded self-retraining.
    """

    def __init__(self, artifacts_dir: Path) -> None:
        self.artifacts_dir = artifacts_dir
        self.model_path = artifacts_dir / "intent_mlp.keras"
        self.vectorizer_path = artifacts_dir / "tfidf_vectorizer.pkl"
        self.labels_path = artifacts_dir / "labels.json"

        self._lock = threading.RLock()
        self.vectorizer: FeatureUnion | None = None
        self.model: tf.keras.Model | None = None
        self.labels: list[str] = []
        self.last_metrics: dict[str, Any] = {}

    def train(self, intents: list[dict[str, Any]], epochs: int = 90) -> dict[str, Any]:
        """Train the TensorFlow MLP classifier on the current intents JSON."""
        texts, y_indices, labels = _extract_dataset(intents)
        if len(labels) < 2:
            raise ValueError("Need at least 2 intents with patterns to train the classifier.")

        # Also measure out-of-sample holdout validation accuracy cleanly
        tr_x, tr_y, va_x, va_y, split_labels = _split_train_val(intents)
        val_acc = 100.0
        if va_x:
            val_vec, val_model, _, _ = _fit_mlp(tr_x, tr_y, len(split_labels), epochs=max(60, epochs - 15))
            val_acc = _eval_accuracy(val_model, val_vec, split_labels, split_labels, va_x, va_y)

        vectorizer, model, final_acc, final_loss = _fit_mlp(texts, y_indices, len(labels), epochs=epochs)
        vocab_size = int(vectorizer.transform([texts[0]]).shape[1])

        metrics = {
            "num_intents": len(labels),
            "num_samples": len(texts),
            "vocab_size": vocab_size,
            "epochs": epochs,
            "train_accuracy": round(final_acc * 100, 2),
            "val_accuracy": val_acc,
            "train_loss": round(final_loss, 4),
        }
        with self._lock:
            self.labels = labels
            self.vectorizer = vectorizer
            self.model = model
            self.last_metrics = metrics
            self._save_artifacts()
        return metrics

    def train_with_guard(
        self,
        intents: list[dict[str, Any]],
        epochs: int = 85,
        max_drop_pct: float = 2.0,
    ) -> dict[str, Any]:
        """
        Train candidate model on holdout split, compare validation accuracy against
        the active model, and promote only if accuracy does not regress.
        """
        tr_x, tr_y, va_x, va_y, split_labels = _split_train_val(intents)
        if len(split_labels) < 2:
            return {
                "promoted": False,
                "reason": "Insufficient intents for guarded training.",
                "val_accuracy": 0.0,
                "previous_val_accuracy": 0.0,
                "train_accuracy": 0.0,
                "metrics": self.last_metrics,
            }

        with self._lock:
            active_model = self.model
            active_vec = self.vectorizer
            active_labels = list(self.labels)
            prev_val = _eval_accuracy(active_model, active_vec, active_labels, split_labels, va_x, va_y) if va_x else float(self.last_metrics.get("val_accuracy", 0.0))

        # Train candidate on train split outside lock so live inference never blocks
        cand_vec, cand_model, split_train_acc, _ = _fit_mlp(tr_x, tr_y, len(split_labels), epochs=max(65, epochs - 10))
        cand_val = _eval_accuracy(cand_model, cand_vec, split_labels, split_labels, va_x, va_y) if va_x else round(split_train_acc * 100, 2)

        # Accuracy guard check
        guard_floor = max(65.0, prev_val - max_drop_pct) if prev_val > 0 else 65.0
        if cand_val < guard_floor:
            return {
                "promoted": False,
                "reason": f"Accuracy guard blocked update (candidate val {cand_val}% < guard floor {round(guard_floor, 2)}%; previous {prev_val}%).",
                "val_accuracy": cand_val,
                "previous_val_accuracy": prev_val,
                "train_accuracy": round(split_train_acc * 100, 2),
                "metrics": self.last_metrics,
            }

        # Guard passed -> train full dataset model and swap atomically
        full_texts, full_y, full_labels = _extract_dataset(intents)
        full_vec, full_model, full_acc, full_loss = _fit_mlp(full_texts, full_y, len(full_labels), epochs=epochs)
        vocab_size = int(full_vec.transform([full_texts[0]]).shape[1])

        new_metrics = {
            "num_intents": len(full_labels),
            "num_samples": len(full_texts),
            "vocab_size": vocab_size,
            "epochs": epochs,
            "train_accuracy": round(full_acc * 100, 2),
            "val_accuracy": cand_val,
            "train_loss": round(full_loss, 4),
        }
        with self._lock:
            self.labels = full_labels
            self.vectorizer = full_vec
            self.model = full_model
            self.last_metrics = new_metrics
            self._save_artifacts()

        return {
            "promoted": True,
            "reason": f"Validation accuracy {cand_val}% passed guard (previous {prev_val}%).",
            "val_accuracy": cand_val,
            "previous_val_accuracy": prev_val,
            "train_accuracy": new_metrics["train_accuracy"],
            "metrics": new_metrics,
        }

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
                    with self._lock:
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
        """Return intents ranked by Neural Network softmax probability (thread-safe)."""
        with self._lock:
            if self.model is None or self.vectorizer is None:
                raise RuntimeError("IntentClassifier is not trained or loaded yet.")
            model = self.model
            vectorizer = self.vectorizer
            labels = list(self.labels)

            word_tfidf = vectorizer.transformer_list[0][1]
            if float(word_tfidf.transform([query.lower()]).sum()) == 0.0:
                return [(lbl, 0.0) for lbl in labels]

            vec = vectorizer.transform([query.lower()]).toarray().astype("float32")
            if float(np.sum(vec)) == 0.0:
                return [(lbl, 0.0) for lbl in labels]

            probs = model.predict(vec, verbose=0)[0]
            ranked = sorted(
                [(labels[i], float(probs[i])) for i in range(len(labels))],
                key=lambda x: x[1],
                reverse=True,
            )
            return ranked
