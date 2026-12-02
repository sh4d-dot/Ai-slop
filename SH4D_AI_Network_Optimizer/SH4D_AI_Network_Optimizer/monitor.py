import socket
import time
from datetime import datetime
import psutil
from database import insert_sample

class NetworkMonitor:
    """Measures this computer's total traffic and periodically probes internet reachability."""
    def __init__(self, probe_interval=12):
        self.previous = psutil.net_io_counters()
        self.previous_time = time.time()
        self.latest = {}
        self.probe_interval = probe_interval
        self.last_probe_time = 0
        self.connection_status = "checking"
        self.latency_ms = None

    def _probe_internet(self, now):
        if now - self.last_probe_time < self.probe_interval:
            return
        self.last_probe_time = now
        # Two independent public endpoints reduce false outage reports.
        for host, port in (("1.1.1.1", 443), ("8.8.8.8", 443)):
            started = time.perf_counter()
            try:
                with socket.create_connection((host, port), timeout=1.2):
                    self.latency_ms = round((time.perf_counter() - started) * 1000, 1)
                    self.connection_status = "online"
                    return
            except OSError:
                continue
        self.latency_ms = None
        self.connection_status = "offline"

    def sample(self):
        now = time.time()
        counters = psutil.net_io_counters()
        elapsed = max(now - self.previous_time, 0.001)
        down_delta = max(counters.bytes_recv - self.previous.bytes_recv, 0)
        up_delta = max(counters.bytes_sent - self.previous.bytes_sent, 0)
        self._probe_internet(now)
        stamp = datetime.now()
        sample = {
            "timestamp": stamp.isoformat(timespec="seconds"),
            "download_mbps": round((down_delta * 8 / elapsed) / 1_000_000, 4),
            "upload_mbps": round((up_delta * 8 / elapsed) / 1_000_000, 4),
            "hour": stamp.hour,
            "weekday": stamp.weekday(),
            "total_bytes": int(down_delta + up_delta),
            "connection_status": self.connection_status,
            "latency_ms": self.latency_ms
        }
        self.previous, self.previous_time = counters, now
        self.latest = sample
        insert_sample(sample)
        return sample
