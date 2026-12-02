
const $ = id => document.getElementById(id);

let trafficHistory = [];
let hourlyData = [];

function number(value, digits = 2) {
  return Number(value || 0).toFixed(digits);
}

function safe(value) {
  return String(value ?? "").replace(/[&<>"']/g, char => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;",
    '"': "&quot;", "'": "&#39;"
  })[char]);
}

function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? safe(value) : date.toLocaleString();
}

function toast(message) {
  const element = $("toast");
  element.textContent = message;
  element.classList.add("show");
  setTimeout(() => element.classList.remove("show"), 3500);
}

function drawLineChart(canvasId, points, series) {
  const canvas = $(canvasId);
  if (!canvas) return;

  const ctx = canvas.getContext("2d");
  const width = Math.max(280, canvas.clientWidth || 600);
  const height = Math.max(180, canvas.clientHeight || 250);
  const dpr = window.devicePixelRatio || 1;

  canvas.width = Math.round(width * dpr);
  canvas.height = Math.round(height * dpr);
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, width, height);

  const left = 45, right = 15, top = 15, bottom = 30;
  const plotW = width - left - right;
  const plotH = height - top - bottom;

  const values = points.flatMap(point =>
    series.map(item => Math.max(0, Number(point[item.key]) || 0))
  );
  const maxY = Math.max(1, Math.ceil(Math.max(...values, 0) * 1.15 * 10) / 10);

  ctx.font = "10px monospace";
  ctx.fillStyle = "#71838a";
  ctx.strokeStyle = "#1b282e";
  ctx.lineWidth = 1;

  for (let i = 0; i <= 4; i++) {
    const y = top + plotH * i / 4;
    ctx.beginPath();
    ctx.moveTo(left, y);
    ctx.lineTo(width - right, y);
    ctx.stroke();

    ctx.textAlign = "right";
    ctx.fillText((maxY * (1 - i / 4)).toFixed(1), left - 8, y + 3);
  }

  series.forEach(item => {
    if (!points.length) return;

    ctx.beginPath();
    ctx.strokeStyle = item.color;
    ctx.lineWidth = 2.2;
    ctx.lineJoin = "round";
    ctx.lineCap = "round";

    points.forEach((point, index) => {
      const x = left + (points.length === 1 ? 0 : index / (points.length - 1)) * plotW;
      const value = Math.max(0, Number(point[item.key]) || 0);
      const y = top + plotH - (value / maxY) * plotH;

      if (index === 0) ctx.moveTo(x, y);
      else ctx.lineTo(x, y);
    });

    ctx.stroke();
  });

  ctx.fillStyle = "#71838a";
  ctx.textAlign = "center";

  if (points.length) {
    [0, .25, .5, .75, 1].forEach(fraction => {
      const index = Math.min(
        points.length - 1,
        Math.round(fraction * (points.length - 1))
      );

      let label = "";
      if (points[index].timestamp) {
        const date = new Date(points[index].timestamp);
        label = date.toLocaleTimeString([], {
          hour: "2-digit", minute: "2-digit"
        });
      } else if (points[index].hour !== undefined) {
        label = `${String(points[index].hour).padStart(2, "0")}:00`;
      }

      ctx.fillText(label, left + fraction * plotW, height - 8);
    });
  } else {
    ctx.textAlign = "center";
    ctx.fillText("NO DATA AVAILABLE", width / 2, height / 2);
  }
}

function renderLive(data) {
  const live = data.live || {};
  const summary = data.summary || {};
  const insights = data.insights || {};

  const down = Number(live.download_mbps || 0);
  const up = Number(live.upload_mbps || 0);
  const status = live.connection_status || "checking";

  $("download").innerHTML = `${number(down)} <small>Mbps</small>`;
  $("upload").innerHTML = `${number(up)} <small>Mbps</small>`;
  $("downMeter").style.width = `${Math.min(down / 50 * 100, 100)}%`;
  $("upMeter").style.width = `${Math.min(up / 20 * 100, 100)}%`;

  $("samples").textContent = Number(summary.samples || 0).toLocaleString();
  $("aiStatus").textContent = (insights.status || "COLLECTING").toUpperCase();
  $("modelNote").textContent = insights.trained_samples
    ? `${Number(insights.trained_samples).toLocaleString()} trained · ${Number(insights.new_samples_since_training || 0).toLocaleString()} new`
    : "Building personal baseline";

  const online = status === "online";
  $("connectionValue").textContent = status.toUpperCase();
  $("connectionValue").classList.toggle("offline", status === "offline");
  $("headerStatus").textContent = online ? "HOTSPOT LINK ONLINE" :
    status === "offline" ? "LINK INTERRUPTED" : "CHECKING CONNECTIVITY";

  $("latencyValue").textContent = live.latency_ms == null
    ? "—" : `${number(live.latency_ms, 1)} ms`;

  $("onlineRate").textContent =
    `${summary.online_percent || 0}% online · ${summary.offline_samples || 0} outage samples`;

  $("learningState").textContent = insights.status || "Collecting data";
  $("learningExplanation").textContent =
    insights.explanation || "Collecting observations.";

  const anomaly = $("anomaly");
  anomaly.textContent = status === "offline"
    ? "⚠ INTERNET REACHABILITY: OFFLINE"
    : insights.anomaly
      ? "⚠ AI FLAG: UNUSUAL TRAFFIC"
      : "✓ AI FLAG: NO ANOMALY";
  anomaly.classList.toggle("alert", !!insights.anomaly || status === "offline");

  $("modelMeta").textContent = insights.trained_at
    ? `Last trained ${formatDate(insights.trained_at)} · ${Number(insights.trained_samples || 0).toLocaleString()} samples · feature v${insights.model_version || "?"}`
    : "Model has not been trained yet.";

  $("retrainHint").textContent = insights.retrain_recommended
    ? "New data is ready. Retraining is recommended."
    : `New online observations since training: ${Number(insights.new_samples_since_training || 0).toLocaleString()}`;

  const patterns = $("patterns");
  patterns.replaceChildren();

  if (insights.patterns?.length) {
    insights.patterns.forEach(pattern => {
      const chip = document.createElement("span");
      chip.className = "pattern-chip";
      chip.textContent =
        `${String(pattern.hour).padStart(2, "0")}:00 · ${pattern.avg_mbps} Mbps`;
      patterns.appendChild(chip);
    });
  } else {
    patterns.textContent = "Collecting enough samples per hour...";
  }

  const recs = $("recommendations");
  recs.replaceChildren();

  (data.recommendations || []).forEach(recommendation => {
    const card = document.createElement("div");
    card.className = `rec ${recommendation.level || "info"}`;

    const title = document.createElement("b");
    title.textContent = recommendation.title || "RECOMMENDATION";

    const detail = document.createElement("p");
    detail.textContent = recommendation.detail || "";

    card.append(title, detail);
    recs.appendChild(card);
  });

  trafficHistory = data.history || [];
  drawLineChart("trafficChart", trafficHistory, [
    { key: "download_mbps", color: "#69f5c5" },
    { key: "upload_mbps", color: "#ad8cff" }
  ]);

  $("chartStatus").textContent =
    `${trafficHistory.length} SAMPLES DISPLAYED`;
}

function renderEvaluation(data) {
  const evaluation = data.evaluation || {};

  $("trainingRuns").textContent =
    Number(evaluation.training_runs || 0).toLocaleString();
  $("predictionTotal").textContent =
    Number(evaluation.prediction_total || 0).toLocaleString();
  $("predictionAnomalies").textContent =
    Number(evaluation.prediction_anomalies || 0).toLocaleString();
  $("predictionRate").textContent =
    `${number(evaluation.prediction_anomaly_rate, 2)}%`;
  $("averageScore").textContent =
    evaluation.average_score == null
      ? "—" : number(evaluation.average_score, 4);

  const history = $("trainingHistory");
  history.replaceChildren();

  if (!data.training_history?.length) {
    history.innerHTML =
      '<tr><td colspan="4" class="empty">No training runs recorded yet. Your existing model predates this history tracker.</td></tr>';
  } else {
    data.training_history.forEach(run => {
      const row = document.createElement("tr");
      row.innerHTML = `
        <td>${safe(formatDate(run.trained_at))}</td>
        <td>${Number(run.trained_samples || 0).toLocaleString()}</td>
        <td>${Number(run.flagged_samples || 0).toLocaleString()}</td>
        <td>${number(run.anomaly_rate, 2)}%</td>
      `;
      history.appendChild(row);
    });
  }

  const feed = $("predictionFeed");
  feed.replaceChildren();

  if (!data.recent_predictions?.length) {
    feed.innerHTML =
      '<div class="empty">No saved predictions yet. Predictions are recorded periodically and whenever an anomaly is detected.</div>';
  } else {
    data.recent_predictions.forEach(prediction => {
      const item = document.createElement("div");
      item.className = `prediction-item ${prediction.prediction === "anomaly" ? "is-anomaly" : ""}`;

      const label = prediction.prediction === "anomaly"
        ? "ANOMALY" : "NORMAL";

      item.innerHTML = `
        <div>
          <strong>${label}</strong>
          <span>${safe(formatDate(prediction.timestamp))}</span>
        </div>
        <small>SCORE ${prediction.score == null ? "—" : number(prediction.score, 4)}</small>
      `;

      feed.appendChild(item);
    });
  }
}

function renderDataset(data) {
  const totals = data.totals || {};

  $("datasetTotal").textContent =
    Number(totals.total || 0).toLocaleString();
  $("datasetOnline").textContent =
    Number(totals.online || 0).toLocaleString();
  $("datasetOffline").textContent =
    Number(totals.offline || 0).toLocaleString();

  $("datasetAvgDown").innerHTML =
    `${number(totals.avg_download)} <small>Mbps</small>`;
  $("datasetPeakDown").innerHTML =
    `${number(totals.peak_download)} <small>Mbps</small>`;

  $("datasetAvgUp").textContent =
    `${number(totals.avg_upload)} Mbps`;
  $("datasetPeakUp").textContent =
    `${number(totals.peak_upload)} Mbps`;
  $("datasetLatency").textContent =
    `${number(totals.avg_latency, 1)} ms`;

  $("datasetPredictions").textContent =
    Number(data.ai_predictions || 0).toLocaleString();
  $("datasetTraining").textContent =
    Number(data.training_runs || 0).toLocaleString();

  $("firstRecord").textContent = formatDate(totals.first_record);
  $("lastRecord").textContent = formatDate(totals.last_record);

  hourlyData = data.hourly || [];
  drawLineChart("hourlyChart", hourlyData, [
    { key: "avg_download", color: "#69f5c5" },
    { key: "avg_upload", color: "#ad8cff" }
  ]);
}

async function fetchJSON(url) {
  const response = await fetch(url, { cache: "no-store" });
  if (!response.ok) {
    throw new Error(`${url} returned HTTP ${response.status}`);
  }
  return response.json();
}

async function refreshLive() {
  try {
    const data = await fetchJSON("/api/live");
    renderLive(data);
  } catch (error) {
    console.error("Live API:", error);
    $("chartStatus").textContent = "LIVE API ERROR";
  }
}

async function refreshEvaluation() {
  try {
    const data = await fetchJSON("/api/evaluation");
    renderEvaluation(data);
  } catch (error) {
    console.error("Evaluation API:", error);
  }
}

async function refreshDataset() {
  try {
    const data = await fetchJSON("/api/dataset");
    renderDataset(data);
  } catch (error) {
    console.error("Dataset API:", error);
  }
}

$("trainBtn").addEventListener("click", async () => {
  const button = $("trainBtn");
  button.disabled = true;
  button.textContent = "TRAINING MODEL...";

  try {
    const response = await fetch("/api/train", { method: "POST" });
    const result = await response.json();

    toast(result.message || "Training completed.");

    if (result.ok) {
      await Promise.all([
        refreshLive(),
        refreshEvaluation(),
        refreshDataset()
      ]);
    }
  } catch (error) {
    console.error(error);
    toast("Training request failed. Check the server terminal.");
  } finally {
    button.disabled = false;
    button.textContent = "⟡ RETRAIN AI MODEL";
  }
});

function refreshAll() {
  refreshLive();
  refreshEvaluation();
  refreshDataset();
}

window.addEventListener("resize", () => {
  drawLineChart("trafficChart", trafficHistory, [
    { key: "download_mbps", color: "#69f5c5" },
    { key: "upload_mbps", color: "#ad8cff" }
  ]);
  drawLineChart("hourlyChart", hourlyData, [
    { key: "avg_download", color: "#69f5c5" },
    { key: "avg_upload", color: "#ad8cff" }
  ]);
});

refreshAll();
setInterval(refreshLive, 2500);
setInterval(refreshEvaluation, 10000);
setInterval(refreshDataset, 15000);
