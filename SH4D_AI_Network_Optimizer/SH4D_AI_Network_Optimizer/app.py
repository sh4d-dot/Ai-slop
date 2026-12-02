
from flask import Flask, render_template, jsonify, Response
from monitor import NetworkMonitor
from database import (
    init_db,
    get_recent,
    get_summary,
    get_learning_stats,
    connect
)
from learner import LearningEngine
from recommendations import build_recommendations

import threading
import time
import csv
import io


app = Flask(__name__)

# Initialize database before loading the AI engine.
init_db()

monitor = NetworkMonitor()
learner = LearningEngine()


def background_worker():
    while True:
        try:
            sample = monitor.sample()
            learner.process(sample)
        except Exception as exc:
            print("Background monitor error:", exc)

        time.sleep(2)


worker = threading.Thread(
    target=background_worker,
    daemon=True
)
worker.start()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/live")
def live():
    latest = monitor.latest or {}

    history = get_recent(90)
    summary = get_summary()
    insights = learner.insights()

    recommendations = build_recommendations(
        latest,
        insights,
        summary
    )

    return jsonify({
        "live": latest,
        "history": history,
        "summary": summary,
        "insights": insights,
        "recommendations": recommendations
    })


@app.route("/api/train", methods=["POST"])
def train():
    result = learner.train()
    return jsonify(result), (200 if result.get("ok") else 400)


@app.route("/api/evaluation")
def evaluation():
    """Return AI training history and prediction statistics."""
    insights = learner.insights()

    return jsonify({
        "model_status": insights["status"],
        "model_version": insights["model_version"],
        "trained_at": insights["trained_at"],
        "trained_samples": insights["trained_samples"],
        "new_samples_since_training":
            insights["new_samples_since_training"],
        "evaluation": insights["evaluation"],
        "training_history": insights["training_history"],
        "recent_predictions": insights["recent_predictions"]
    })


@app.route("/api/dataset")
def dataset():
    """Return compact database statistics and traffic distributions."""
    with connect() as conn:

        totals = conn.execute("""
            SELECT
                COUNT(*) AS total,
                SUM(CASE WHEN connection_status='online'
                    THEN 1 ELSE 0 END) AS online,
                SUM(CASE WHEN connection_status='offline'
                    THEN 1 ELSE 0 END) AS offline,
                AVG(download_mbps) AS avg_download,
                MAX(download_mbps) AS peak_download,
                AVG(upload_mbps) AS avg_upload,
                MAX(upload_mbps) AS peak_upload,
                AVG(latency_ms) AS avg_latency,
                MIN(timestamp) AS first_record,
                MAX(timestamp) AS last_record
            FROM samples
        """).fetchone()

        hourly = conn.execute("""
            SELECT
                hour,
                COUNT(*) AS samples,
                AVG(download_mbps) AS avg_download,
                AVG(upload_mbps) AS avg_upload
            FROM samples
            GROUP BY hour
            ORDER BY hour
        """).fetchall()

        prediction_count = conn.execute("""
            SELECT COUNT(*) AS total
            FROM ai_predictions
        """).fetchone()["total"]

        training_count = conn.execute("""
            SELECT COUNT(*) AS total
            FROM ai_training_runs
        """).fetchone()["total"]

    result = dict(totals)

    for key in (
        "avg_download",
        "peak_download",
        "avg_upload",
        "peak_upload",
        "avg_latency"
    ):
        result[key] = round(float(result[key] or 0), 3)

    result["online"] = result["online"] or 0
    result["offline"] = result["offline"] or 0

    return jsonify({
        "totals": result,
        "hourly": [dict(row) for row in hourly],
        "ai_predictions": prediction_count,
        "training_runs": training_count
    })


@app.route("/api/export")
def export_data():
    """Export all recorded network samples as CSV."""
    rows = get_recent(200000)

    output = io.StringIO()

    fields = [
        "timestamp",
        "download_mbps",
        "upload_mbps",
        "hour",
        "weekday",
        "total_bytes",
        "connection_status",
        "latency_ms"
    ]

    writer = csv.DictWriter(
        output,
        fieldnames=fields
    )

    writer.writeheader()
    writer.writerows(rows)

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={
            "Content-Disposition":
                "attachment; filename=sh4d_network_history.csv"
        }
    )


if __name__ == "__main__":
    print("\n========================================")
    print(" SH4D NETWORK INTELLIGENCE")
    print(" AI ADAPTIVE MONITORING SYSTEM")
    print("========================================")
    print(" Local dashboard: http://127.0.0.1:5000")
    print(" Monitoring interval: 2 seconds")
    print(" Internet probe interval: 12 seconds")
    print("========================================\n")

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False,
        threaded=True
    )
