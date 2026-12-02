
from pathlib import Path
from datetime import datetime
import math

import joblib
import numpy as np

from sklearn.ensemble import IsolationForest
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from database import (
    get_training_rows,
    get_learning_stats,
    get_summary,
    connect
)

MODEL_PATH = Path(__file__).with_name("network_anomaly_model.joblib")
FEATURE_VERSION = 3


def make_features(rows):
    features = []

    for r in rows:
        hour = int(r.get("hour", 0))
        weekday = int(r.get("weekday", 0))

        features.append([
            float(r.get("download_mbps", 0) or 0),
            float(r.get("upload_mbps", 0) or 0),
            math.sin(2 * math.pi * hour / 24),
            math.cos(2 * math.pi * hour / 24),
            math.sin(2 * math.pi * weekday / 7),
            math.cos(2 * math.pi * weekday / 7)
        ])

    return np.asarray(features, dtype=float)


class LearningEngine:

    def __init__(self):
        self.model = None
        self.last_anomaly = False
        self.last_score = None
        self.last_status = "waiting"
        self.trained_at = None
        self.trained_samples = 0
        self.model_version = None
        self.prediction_counter = 0
        self._ensure_prediction_schema()

        if MODEL_PATH.exists():
            try:
                saved = joblib.load(MODEL_PATH)

                if (
                    isinstance(saved, dict)
                    and saved.get("feature_version") == FEATURE_VERSION
                ):
                    self.model = saved["model"]
                    self.trained_at = saved.get("trained_at")
                    self.trained_samples = int(
                        saved.get("trained_samples", 0)
                    )
                    self.model_version = FEATURE_VERSION

            except Exception as exc:
                print("Could not load saved model:", exc)

    def _ensure_prediction_schema(self):
        """Separate legacy sampled predictions from complete logging."""
        try:
            with connect() as conn:
                columns = {
                    row[1] for row in
                    conn.execute("PRAGMA table_info(ai_predictions)")
                }

                if "logging_version" not in columns:
                    conn.execute("""
                        ALTER TABLE ai_predictions
                        ADD COLUMN logging_version INTEGER NOT NULL DEFAULT 0
                    """)
        except Exception as exc:
            print("Prediction schema migration error:", exc)
    
    def _record_prediction(self, sample, prediction, score):
  
        self.prediction_counter += 1
        try:
            with connect() as conn:
                conn.execute("""
                    INSERT INTO ai_predictions(
                        timestamp, prediction, score,
                        model_version, connection_status,
                        logging_version
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    sample["timestamp"],
                    prediction,
                    score,
                    self.model_version,
                    sample.get("connection_status", "unknown"),
                    2
                ))
        except Exception as exc:
            print("Prediction history error:", exc)


    def process(self, sample):

        if sample.get("connection_status") != "online":
            self.last_anomaly = False
            self.last_score = None

            self.last_status = (
                "offline"
                if sample.get("connection_status") == "offline"
                else "checking"
            )
            return

        if self.model is None:
            self.last_status = "collecting"
            return

        try:
            x = make_features([sample])

            prediction = int(self.model.predict(x)[0])
            score = round(
                float(self.model.decision_function(x)[0]), 6
            )

            self.last_score = score
            self.last_anomaly = prediction == -1

            self.last_status = (
                "anomaly" if self.last_anomaly else "normal"
            )

            self._record_prediction(
                sample,
                self.last_status,
                score
            )

        except Exception as exc:
            self.last_status = "model_error"
            self.last_score = None
            print("AI inference error:", exc)

    def train(self):

        rows = get_training_rows(200000)

        if len(rows) < 100:
            return {
                "ok": False,
                "message": (
                    f"Need at least 100 online observations. "
                    f"Currently have {len(rows)}."
                )
            }

        try:
            x = make_features(rows)

            model = Pipeline([
                ("scale", StandardScaler()),
                ("detector", IsolationForest(
                    n_estimators=200,
                    contamination=0.035,
                    random_state=42,
                    n_jobs=-1
                ))
            ])

            model.fit(x)

            # Descriptive in-sample diagnostics.
            predictions = model.predict(x)
            scores = model.decision_function(x)

            flagged = int(np.sum(predictions == -1))
            anomaly_rate = round(flagged / len(rows) * 100, 2)

            mean_score = round(float(np.mean(scores)), 6)
            min_score = round(float(np.min(scores)), 6)
            max_score = round(float(np.max(scores)), 6)

            now = datetime.now().isoformat(timespec="seconds")
            total = get_summary()["samples"]
            excluded_offline = max(0, total - len(rows))

            # Preserve the existing model file until the new model is ready.
            temporary_path = MODEL_PATH.with_suffix(".tmp")

            joblib.dump({
                "feature_version": FEATURE_VERSION,
                "model": model,
                "trained_at": now,
                "trained_samples": len(rows)
            }, temporary_path)

            temporary_path.replace(MODEL_PATH)

            with connect() as conn:
                conn.execute("""
                    INSERT INTO ai_training_runs(
                        trained_at, feature_version, trained_samples,
                        excluded_offline, flagged_samples, anomaly_rate,
                        mean_score, min_score, max_score, status
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    now,
                    FEATURE_VERSION,
                    len(rows),
                    excluded_offline,
                    flagged,
                    anomaly_rate,
                    mean_score,
                    min_score,
                    max_score,
                    "success"
                ))

            self.model = model
            self.trained_at = now
            self.trained_samples = len(rows)
            self.model_version = FEATURE_VERSION
            self.last_status = "trained"

            return {
                "ok": True,
                "message": (
                    f"Model trained using {len(rows):,} online "
                    f"observations. {flagged:,} training observations "
                    f"were flagged ({anomaly_rate}%)."
                ),
                "trained_samples": len(rows),
                "excluded_offline": excluded_offline,
                "flagged_samples": flagged,
                "anomaly_rate": anomaly_rate,
                "mean_score": mean_score
            }

        except Exception as exc:
            print("Training error:", exc)
            return {
                "ok": False,
                "message": f"Training failed: {exc}"
            }

    def insights(self):

        stats = get_learning_stats()
        hourly = stats["hourly"]

        ranked = sorted(
            (
                (int(r["hour"]), float(r["avg_rate"]), int(r["n"]))
                for r in hourly
            ),
            key=lambda z: z[1],
            reverse=True
        )

        patterns = [
            {
                "hour": h,
                "avg_mbps": round(v, 3),
                "samples": n
            }
            for h, v, n in ranked[:3]
            if n >= 5
        ]

        quiet = sorted(ranked, key=lambda z: z[1])

        quiet_hour = next(
            (
                {
                    "hour": h,
                    "avg_mbps": round(v, 3),
                    "samples": n
                }
                for h, v, n in quiet
                if n >= 5
            ),
            None
        )

        online_count = stats["online_samples"]

        status = (
            "Model trained" if self.model
            else "Learning baseline" if online_count >= 30
            else "Collecting data"
        )

        new_samples = (
            max(0, online_count - self.trained_samples)
            if self.model else online_count
        )

        # Read real training and prediction history.
        with connect() as conn:
            runs = conn.execute("""
                SELECT * FROM ai_training_runs
                ORDER BY id DESC LIMIT 10
            """).fetchall()

            prediction_stats = conn.execute("""
                SELECT
                    COUNT(*) AS total,
                    SUM(CASE WHEN prediction='anomaly' THEN 1 ELSE 0 END)
                        AS anomalies,
                    AVG(score) AS avg_score
                FROM ai_predictions
                WHERE logging_version = 2
            """).fetchone()

            recent_predictions = conn.execute("""
                SELECT timestamp, prediction, score
                FROM ai_predictions
                WHERE logging_version = 2
                ORDER BY id DESC LIMIT 20
            """).fetchall()

        latest_run = dict(runs[0]) if runs else None

        prediction_total = prediction_stats["total"] or 0
        prediction_anomalies = prediction_stats["anomalies"] or 0

        return {
            "status": status,
            "samples": stats["samples"],
            "online_samples": online_count,
            "anomaly": self.last_anomaly,
            "score": self.last_score,
            "inference_status": self.last_status,
            "patterns": patterns,
            "quiet_hour": quiet_hour,
            "trained_at": self.trained_at,
            "trained_samples": self.trained_samples,
            "model_version": self.model_version,
            "new_samples_since_training": new_samples,
            "retrain_recommended": bool(
                self.model and new_samples >= 500
            ),
            "evaluation": {
                "training_runs": len(runs),
                "latest_run": latest_run,
                "prediction_total": prediction_total,
                "prediction_anomalies": prediction_anomalies,
                "prediction_normal": (
                    prediction_total - prediction_anomalies
                ),
                "prediction_anomaly_rate": round(
                    prediction_anomalies * 100 / prediction_total, 2
                ) if prediction_total else 0,
                "average_score": (
                    round(float(prediction_stats["avg_score"]), 6)
                    if prediction_stats["avg_score"] is not None
                    else None
                )
            },
            "training_history": [
                dict(r) for r in runs
            ],
            "recent_predictions": [
                dict(r) for r in recent_predictions
            ],
            "explanation": (
                "Isolation Forest learns your personal traffic "
                "patterns from download speed, upload speed, and "
                "cyclic time features. Historical latency is excluded. "
                "Training anomaly rates are in-sample diagnostics, "
                "not accuracy measurements. Offline observations "
                "are excluded from training."
            )
        }
