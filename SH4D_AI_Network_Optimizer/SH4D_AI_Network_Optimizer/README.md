# SH4D AI Network Optimizer — Adaptive Edition

A local Windows-friendly AI class project for a laptop using a phone hotspot. It monitors whole-computer network throughput, probes internet reachability, learns the user's online traffic patterns, detects unusual traffic windows, and provides advisory optimization suggestions.

## New in this edition
- Preserves your existing `network_data.db` history and automatically migrates its schema.
- Separately records internet reachability and approximate probe latency.
- Uses cyclic hour/day features, so time-of-day is represented correctly around midnight and weekdays.
- Excludes recorded offline periods from Isolation Forest training.
- Shows online percentage, outage samples, probe latency, and model freshness.
- Recommends quieter observed hours for large downloads where appropriate.
- Exports connection status and latency in the CSV.
- Draws the traffic chart with native canvas, so the dashboard does not need a third-party chart CDN to work while the hotspot is offline.

## Run on Windows 10/11
1. Extract the ZIP.
2. Double-click `run.bat` and allow dependencies to install.
3. Keep the terminal open.
4. Open `http://127.0.0.1:5000`.
5. Click **RETRAIN AI MODEL** to train the upgraded feature set. The previous v1 model is intentionally not reused because its feature format is incompatible.

## Preserve your existing data
Follow `UPGRADE_INSTRUCTIONS.md` to copy the new source files over the old project while keeping `network_data.db`. The database migration adds new columns without deleting existing observations.

## What the monitor measures
- Whole-computer bytes received/sent, converted to Mbps.
- Internet reachability checked every 12 seconds by attempting TCP connections to two public endpoints.
- Approximate TCP connection setup time in milliseconds.

A failed probe is only an estimate of internet unreachability; carrier restrictions or firewalls can cause false offline results. The monitor does not inspect the contents of network traffic.

## AI model
The learning pipeline uses StandardScaler + Isolation Forest. Features are download Mbps, upload Mbps, cyclic hour, cyclic weekday, and probe latency. Training requires at least 100 online observations. The model is unsupervised; an anomaly flag means unusual relative to the learned baseline, not necessarily malicious.

The dashboard recommends retraining after 500 new online observations. Retraining is manual so the user can choose when to refresh the baseline.

## Important limitations
This project monitors only the computer. It does not measure per-application traffic, other devices on the Huawei hotspot, mobile signal strength, or carrier-side congestion. It does not automatically change hotspot settings or throttle traffic. Recommendations are advisory.

See `PROJECT_REPORT.md` for the academic explanation, methodology, evaluation plan, and limitations.
