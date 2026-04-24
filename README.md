# 🎻 VIOLA Analyzer

A modular AI-powered audience analysis tool that uses **Google Gemini** to process real-time audience messages and send adaptive parameter updates over **OSC (Open Sound Control)**.

---

## Overview

VIOLA Analyzer listens to audience messages, batches them over a configurable interval, and sends them to Gemini for analysis. The resulting parameters (e.g., energy, mood, tension) are then dispatched via OSC to a connected system (e.g., a live performance environment or audio engine).

Latency at every stage of the pipeline is measured and logged to `performance_report.txt`.

---

## Project Structure

```
viola_analyzer/
├── config.py          # All constants: API key, OSC settings, timing, initial params
├── gemini_client.py   # Gemini API wrapper — returns (parsed_json, api_latency_ms)
├── logger.py          # PerformanceLogger — writes per-cycle latency breakdown to file
├── main.py            # CLI entry point: simulate, exit, or manual message injection
├── osc_handler.py     # OSC UDP client — send_params(params, ramp_ms)
├── processor.py       # Shared state, audience_buffer, analysis loop, latency computation
├── simulation.py      # Random simulation: 9 scenario groups over 10 minutes
└── README.md
```

---

## Requirements

- Python 3.10+
- See `requirements.txt` for dependencies

Install dependencies:
```bash
pip install -r requirements.txt
```

---

## Configuration

Edit `config.py` to set your values before running:

| Constant | Description | Default |
|---|---|---|
| `GEMINI_API_KEY` | Your Google Gemini API key | `"..."` |
| `GEMINI_MODEL` | Gemini model identifier | `"models/gemini-2.5-flash"` |
| `OSC_IP` | Target IP for OSC messages | `"127.0.0.1"` |
| `OSC_PORT` | Target port for OSC messages | `8000` |
| `K_INTERVAL` | Analysis cycle interval (seconds) | `60` |
| `SIMULATION_DURATION` | Total simulation duration (seconds) | `600` |

---

## Usage

```bash
python main.py
```

Once running, you'll see a prompt. Available commands:

| Command | Description |
|---|---|
| `simulate` | Start the 10-minute random audience simulation |
| `exit` | Quit the program |
| *(any text)* | Manually inject a message into the buffer |

---

## Simulation

The simulation (`simulation.py`) draws from **9 scenario groups** covering a range of audience moods (e.g., excitement, confusion, reflection, boredom). Messages are scattered randomly across the 10-minute window using `random.uniform(5, 540)`, matching real-world unpredictable audience behaviour.

---

## Latency Metrics

Each analysis cycle reports the following metrics to `performance_report.txt`:

| Metric | Description |
|---|---|
| `api_ms` | Gemini HTTP round-trip time only |
| `llm_to_update_ms` ⭐ | Gemini call start → OSC send complete (key metric) |
| `cycle_ms` | Full processing time including buffer drain |
| `avg_msg_wait_ms` | Average time messages sat in the buffer before processing |
| `max_e2e_ms` | Earliest message in batch → OSC send (worst-case user experience) |

> **`llm_to_update_ms`** is the primary latency metric: it measures how quickly the system translates audience input into a parameter update.

---

## Output

- **Console** — live cycle summaries with latency info
- **`performance_report.txt`** — full per-cycle log written to the working directory

---

## Notes

- OSC messages are sent to `OSC_IP:OSC_PORT` via UDP — make sure your target is listening.
- If no OSC receiver is running, the send will silently fail (UDP is fire-and-forget).
- Each message is timestamped on entry to `add_message()` using `time.perf_counter()` for accurate wait-time tracking.
