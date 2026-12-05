"""Logs every traffic sample so you can build historical speed profiles later."""
import sqlite3
import time
from pathlib import Path


class SampleStore:
    def __init__(self, path: str):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute(
            """CREATE TABLE IF NOT EXISTS flow_samples (
                ts INTEGER, lat REAL, lon REAL,
                current_kph REAL, free_flow_kph REAL, confidence REAL, closed INTEGER)"""
        )

    def log(self, lat, lon, flow) -> None:
        self.db.execute(
            "INSERT INTO flow_samples VALUES (?,?,?,?,?,?,?)",
            (int(time.time()), lat, lon, flow.current_kph, flow.free_flow_kph, flow.confidence, int(flow.closed)),
        )
        self.db.commit()
