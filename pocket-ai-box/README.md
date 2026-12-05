# Pocket AI Box — starter software

A screenless, fan-cooled compute box that runs AI models locally. Your phone is the screen.

- `server.py` — box server (Python standard library only). Serves the chat page, streams replies
  from the AI engine, and reports battery, chip temperature and fan state at `/api/status`.
- `static/index.html` — phone chat page. Open it in the phone's browser and use
  "Add to Home Screen" so it feels like an app.

## Try it on any computer (no AI engine)

```sh
python3 server.py --mock
# open http://localhost:8080
```

## On the box (Orange Pi / RK3588 board)

1. Build llama.cpp and download a small model in GGUF format (start with a 3B model, 4-bit).
2. Start the AI engine:
   ```sh
   llama-server -m model.gguf --port 8081 -t 8
   ```
3. Start the box server:
   ```sh
   python3 server.py --engine http://127.0.0.1:8081
   ```
4. Turn on the box's Wi-Fi hotspot, connect your phone, and open `http://<box-ip>:8080`.

The status bar shows words per second, which is the main number for the test plan.
Battery and temperature come from Linux `/sys`. Their paths differ by board, so adjust
`device_status()` in `server.py` if they show `–`.
