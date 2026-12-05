#!/usr/bin/env python3
"""Pocket AI Box - box server.

Serves the phone chat page, relays chat to a local AI engine
(llama.cpp's `llama-server`, OpenAI-compatible API) and reports device
status (battery, chip temperature, fan). Python standard library only.

Run:  python3 server.py              # expects llama-server on :8081
      python3 server.py --mock       # no AI engine; echoes, for UI testing
"""

import argparse
import glob
import json
import os
import time
import urllib.error
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")


def read_first(pattern, cast=str):
    """Read the first sysfs file that matches pattern, or return None."""
    for path in sorted(glob.glob(pattern)):
        try:
            with open(path) as f:
                return cast(f.read().strip())
        except (OSError, ValueError):
            continue
    return None


def device_status():
    """Best-effort status from Linux sysfs. Missing values come back as None."""
    temps = []
    for path in glob.glob("/sys/class/thermal/thermal_zone*/temp"):
        try:
            with open(path) as f:
                temps.append(int(f.read().strip()) / 1000)
        except (OSError, ValueError):
            pass
    return {
        "battery_pct": read_first("/sys/class/power_supply/*/capacity", int),
        "charging": read_first("/sys/class/power_supply/*/status"),
        "chip_temp_c": round(max(temps), 1) if temps else None,
        # Fan speed; the exact path depends on the board and the fan driver.
        "fan_state": read_first("/sys/class/thermal/cooling_device*/cur_state", int),
        "time": time.time(),
    }


class Handler(SimpleHTTPRequestHandler):
    engine_url = "http://127.0.0.1:8081"
    mock = False

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=STATIC_DIR, **kwargs)

    def log_message(self, fmt, *args):  # quieter logs
        pass

    def send_json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/status":
            return self.send_json(device_status())
        return super().do_GET()

    def do_POST(self):
        if self.path != "/api/chat":
            return self.send_json({"error": "not found"}, 404)
        try:
            length = int(self.headers.get("Content-Length", 0))
            req = json.loads(self.rfile.read(length) or b"{}")
            messages = req["messages"]
        except (ValueError, KeyError):
            return self.send_json({"error": "expected {messages: [...]}"}, 400)

        # Stream plain text chunks back to the phone.
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        try:
            for chunk in (self.mock_stream(messages) if self.mock else self.engine_stream(messages)):
                self.wfile.write(chunk.encode())
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass  # phone went away mid-reply

    def mock_stream(self, messages):
        text = f"(mock engine) You said: {messages[-1].get('content', '')}"
        for word in text.split(" "):
            time.sleep(0.08)
            yield word + " "

    def engine_stream(self, messages):
        payload = json.dumps({"messages": messages, "stream": True}).encode()
        req = urllib.request.Request(
            self.engine_url + "/v1/chat/completions",
            data=payload,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=300) as resp:
                for raw in resp:
                    line = raw.decode().strip()
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        delta = json.loads(data)["choices"][0]["delta"].get("content")
                    except (ValueError, KeyError, IndexError):
                        continue
                    if delta:
                        yield delta
        except urllib.error.URLError as e:
            yield f"\n[AI engine not reachable at {self.engine_url}: {e.reason}]"


def main():
    ap = argparse.ArgumentParser(description="Pocket AI Box server")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--engine", default="http://127.0.0.1:8081",
                    help="llama-server base URL (OpenAI-compatible)")
    ap.add_argument("--mock", action="store_true", help="fake AI engine for UI testing")
    args = ap.parse_args()

    Handler.engine_url = args.engine.rstrip("/")
    Handler.mock = args.mock
    print(f"Pocket AI Box on http://{args.host}:{args.port}  "
          f"(engine: {'mock' if args.mock else Handler.engine_url})")
    ThreadingHTTPServer((args.host, args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
