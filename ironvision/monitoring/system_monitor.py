from __future__ import annotations

import socket
import time
from pathlib import Path
from dataclasses import dataclass

import psutil


@dataclass(slots=True)
class SystemMetrics:
    cpu: float
    memory: float
    disk: float
    battery: float | None
    charging: bool
    network_sent_mbps: float
    network_recv_mbps: float
    hostname: str


class SystemMonitor:
    def __init__(self) -> None:
        self._last_net = psutil.net_io_counters()
        self._last_time = time.monotonic()

    def sample(self) -> SystemMetrics:
        now = time.monotonic()
        net = psutil.net_io_counters()
        elapsed = max(0.1, now - self._last_time)
        sent = (net.bytes_sent - self._last_net.bytes_sent) * 8 / elapsed / 1_000_000
        recv = (net.bytes_recv - self._last_net.bytes_recv) * 8 / elapsed / 1_000_000
        self._last_net = net
        self._last_time = now

        battery = psutil.sensors_battery()
        return SystemMetrics(
            cpu=psutil.cpu_percent(interval=None),
            memory=psutil.virtual_memory().percent,
            disk=psutil.disk_usage(Path.home().anchor or "/").percent,
            battery=None if battery is None else float(battery.percent),
            charging=False if battery is None else bool(battery.power_plugged),
            network_sent_mbps=max(0.0, sent),
            network_recv_mbps=max(0.0, recv),
            hostname=socket.gethostname(),
        )
