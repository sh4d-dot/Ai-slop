def build_recommendations(live, insights, summary):
    recs = []
    status = live.get("connection_status", "checking")
    down = float(live.get("download_mbps", 0) or 0)
    up = float(live.get("upload_mbps", 0) or 0)
    latency = live.get("latency_ms")
    if status == "offline":
        recs.append({"level":"warning", "title":"Internet reachability lost",
                     "detail":"The laptop could not reach either connectivity-check endpoint. Check the Huawei hotspot, mobile data, and signal. The monitor keeps recording the outage separately."})
    elif status == "online" and latency is not None and latency > 180:
        recs.append({"level":"warning", "title":"High connection latency",
                     "detail":f"The latest connectivity probe took {latency:.0f} ms. Move the phone closer to a window or laptop, improve mobile signal, and avoid heavy background uploads during calls or gaming."})
    if insights.get("anomaly") and status == "online":
        recs.append({"level":"warning","title":"Unusual traffic pattern",
                     "detail":"The latest online traffic window differs from the personal baseline. Check active downloads, cloud sync, updates, and browser tabs before assuming it is malicious."})
    if up > max(down * 0.8, 2):
        recs.append({"level":"info","title":"Upload activity is relatively high",
                     "detail":"Cloud backups, file uploads, or video calls may be using upstream bandwidth. Pause nonessential transfers if latency-sensitive tasks are struggling."})
    peak = insights.get("patterns", [])
    quiet = insights.get("quiet_hour")
    if peak and quiet and peak[0]["hour"] != quiet["hour"]:
        recs.append({"level":"success","title":"Schedule large downloads strategically",
                     "detail":f"Your observed quietest hour is around {quiet['hour']:02d}:00 ({quiet['avg_mbps']:.2f} Mbps average) versus your busiest around {peak[0]['hour']:02d}:00. If your mobile plan and routine allow, try large downloads in the quieter period. This is a usage pattern, not a guarantee of better carrier speed."})
    if insights.get("retrain_recommended"):
        recs.append({"level":"info","title":"Refresh the personal AI baseline",
                     "detail":f"You have collected {insights['new_samples_since_training']:,} online observations since the last training. Retrain to include the newer behavior in the baseline."})
    if summary.get("samples", 0) >= 100 and summary.get("online_percent", 0) < 98:
        recs.append({"level":"info","title":"Connection interruptions recorded",
                     "detail":f"About {100-summary['online_percent']:.1f}% of observations were marked offline. Check hotspot availability and mobile signal if those interruptions were unexpected."})
    if not recs:
        recs.append({"level":"success","title":"No immediate action suggested",
                     "detail":"The latest sample shows no obvious issue. Continue collecting observations across different activities and times so recommendations become more representative."})
    return recs
