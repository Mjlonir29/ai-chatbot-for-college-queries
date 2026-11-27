"""Generate Training Accuracy/Loss curves and a Confusion Matrix for the project report."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import StratifiedKFold
import tensorflow as tf

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from ai.intent_nn import build_vectorizer  # noqa: E402


def run_evaluation() -> None:
    intents_path = BASE_DIR / "data" / "intents.json"
    out_dir = BASE_DIR / "evaluation" / "outputs"
    out_dir.mkdir(parents=True, exist_ok=True)

    with open(intents_path, "r", encoding="utf-8") as f:
        intents = json.load(f)["intents"]

    texts: list[str] = []
    y_indices: list[int] = []
    labels: list[str] = []

    for intent in intents:
        patterns = [p.strip() for p in intent.get("patterns", []) if p.strip()]
        if not patterns:
            continue
        labels.append(intent["tag"])
        idx = len(labels) - 1
        for p in patterns:
            texts.append(p.lower())
            y_indices.append(idx)

    vectorizer = build_vectorizer()
    X = vectorizer.fit_transform(texts).toarray().astype("float32")
    y = np.array(y_indices, dtype="int32")

    # 1. Full training curve for report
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
    history = model.fit(X, y, epochs=90, batch_size=16, verbose=0)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    axes[0].plot(history.history["accuracy"], color="#2563eb", linewidth=2)
    axes[0].set_title("TensorFlow MLP Training Accuracy")
    axes[0].set_xlabel("Epoch")
    axes[0].set_ylabel("Accuracy")
    axes[0].grid(alpha=0.3)

    axes[1].plot(history.history["loss"], color="#dc2626", linewidth=2)
    axes[1].set_title("TensorFlow MLP Training Loss")
    axes[1].set_xlabel("Epoch")
    axes[1].set_ylabel("Sparse Categorical Crossentropy")
    axes[1].grid(alpha=0.3)

    plt.tight_layout()
    plt.savefig(out_dir / "training_curves.png", dpi=150)
    plt.close()

    # 2. 5-fold Stratified Cross-Validation for honest generalization metrics
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    oof_preds = np.zeros_like(y)

    for train_idx, val_idx in skf.split(X, y):
        tf.keras.backend.clear_session()
        fold_model = tf.keras.Sequential(
            [
                tf.keras.layers.Input(shape=(X.shape[1],)),
                tf.keras.layers.Dense(64, activation="relu"),
                tf.keras.layers.Dropout(0.3),
                tf.keras.layers.Dense(32, activation="relu"),
                tf.keras.layers.Dense(len(labels), activation="softmax"),
            ]
        )
        fold_model.compile(
            optimizer=tf.keras.optimizers.Adam(learning_rate=0.008),
            loss="sparse_categorical_crossentropy",
            metrics=["accuracy"],
        )
        fold_model.fit(X[train_idx], y[train_idx], epochs=90, batch_size=16, verbose=0)
        preds = np.argmax(fold_model.predict(X[val_idx], verbose=0), axis=1)
        oof_preds[val_idx] = preds

    cv_acc = float(np.mean(oof_preds == y))
    cm = confusion_matrix(y, oof_preds)

    fig, ax = plt.subplots(figsize=(10, 8.5))
    im = ax.imshow(cm, cmap="Blues")
    ax.figure.colorbar(im, ax=ax)
    ax.set(
        xticks=np.arange(len(labels)),
        yticks=np.arange(len(labels)),
        xticklabels=labels,
        yticklabels=labels,
        title=f"5-Fold CV Confusion Matrix (Accuracy: {cv_acc * 100:.1f}%)",
        ylabel="True Intent",
        xlabel="Predicted Intent",
    )
    plt.setp(ax.get_xticklabels(), rotation=45, ha="right", rotation_mode="anchor", fontsize=8)
    plt.setp(ax.get_yticklabels(), fontsize=8)

    thresh = cm.max() / 2.0
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            ax.text(
                j,
                i,
                format(cm[i, j], "d"),
                ha="center",
                va="center",
                color="white" if cm[i, j] > thresh else "black",
                fontsize=7,
            )

    plt.tight_layout()
    plt.savefig(out_dir / "confusion_matrix.png", dpi=150)
    plt.close()

    report = classification_report(y, oof_preds, target_names=labels, zero_division=0)
    (out_dir / "classification_report.txt").write_text(
        f"5-Fold Cross-Validation Accuracy: {cv_acc * 100:.2f}%\n\n{report}",
        encoding="utf-8",
    )
    print(f"Evaluation complete! 5-Fold CV Accuracy: {cv_acc * 100:.2f}%")
    print(f"Saved plots and report to: {out_dir}")


if __name__ == "__main__":
    run_evaluation()
