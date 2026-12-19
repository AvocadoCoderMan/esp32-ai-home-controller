# Self-Hosted Voice-Controlled Smart Home

A privacy-conscious, DIY smart home assistant. Say a wake word to a small ESP32 microphone node, speak naturally, and a local Python server transcribes your request, lets an LLM decide what to do, and switches real devices over ESP-NOW. The assistant also keeps a small long-term memory, so it remembers facts about you between sessions.

> **Status:** work in progress. The ESP32 audio streaming, voice-activity detection, LLM tool calling, persistent memory and device control all work on their own. The speech-to-text and text-to-speech stages that join them into one hands-free loop are still being built (see the [Roadmap](#roadmap)).

---

## Features

- **Hands-free voice input.** An ESP32 node detects the wake word and streams 16 kHz mono audio to the server over UDP.
- **Smart endpointing.** WebRTC VAD (most aggressive mode) detects when you stop talking and tells the ESP32 to close the stream, so there is no push-to-talk.
- **LLM tool calling.** Gemini 2.5 Flash, accessed through [OpenRouter](https://openrouter.ai), decides when to control a device, save a memory or just chat. The model can be swapped with one line.
- **Persistent memory.** The assistant stores and forgets key/value facts in `memory.json`, capped at 25 entries. The model prunes the least relevant one when the bank is full.
- **Short-term conversation history.** The last 20 messages are kept and expire after 30 minutes of inactivity.
- **Wireless device control.** A USB-attached ESP32 "antenna" bridges the host to devices using ESP-NOW, so there is no Wi-Fi setup, cloud or hub per device.
- **Alternative trigger: double snap.** `eavesdropper.py` detects a double finger-snap by analysing the 15–20 kHz band with an FFT.
- **Built-in audio hosting.** A tiny HTTP server serves generated speech WAV files to the ESP32's media player.

## Architecture

```mermaid
flowchart LR
    subgraph Satellite["ESP32 voice node"]
        MIC[Microphone + wake word]
        SPK[Speaker / media player]
    end

    subgraph Host["Host (Raspberry Pi / Linux)"]
        MAIN["main.py<br/>state machine + VAD"]
        STT["Speech-to-text<br/>(planned)"]
        AI["ai.py<br/>LLM + tools + memory"]
        TTS["Text-to-speech<br/>(planned)"]
        HTTP["audio_server.py<br/>HTTP file server"]
        DEV["run_device.py<br/>serial bridge"]
    end

    LLM[("OpenRouter<br/>Gemini 2.5 Flash")]
    ANT["ESP32 antenna<br/>(USB serial)"]
    DEVICES["Smart devices<br/>(ESP-NOW)"]

    MIC -- "UDP audio + START/STOP" --> MAIN
    MAIN --> STT --> AI
    AI <--> LLM
    AI -- "device actions" --> DEV --> ANT -- ESP-NOW --> DEVICES
    AI --> TTS --> HTTP -- "WAV over HTTP" --> SPK
```

### How a request flows

1. The ESP32 hears the wake word and sends `START`, then streams raw audio (16 kHz, 16-bit, mono PCM) to UDP port 5000.
2. `main.py` slices the stream into 30 ms frames and runs each through WebRTC VAD. After 1.5 s of silence it sends `STOP` back to the ESP32. The ESP32 also enforces its own 15 s timeout.
3. The captured audio is transcribed to text (STT stage, planned).
4. `ai.py` sends the text, the recent chat history and the memory bank to the LLM along with the tool definitions from `config/ai_tools.json`.
5. The model replies with one or more tool calls:
   - `trigger_smart_home` switches a device and includes a short `spoken_response`.
   - `save_memory` / `delete_memory` manage the long-term memory bank.
6. Device actions are sent over USB serial to the ESP32 antenna as `MAC|CODE`, and the antenna forwards them to the target device over ESP-NOW.
7. The spoken reply is synthesised to a WAV in `data/audio_output/` and played by the ESP32 (TTS stage, planned).

## Project structure

```
.
├── src/
│   ├── host/                 # Raspberry Pi (main.py, ai.py, audio_server.py, run_device.py)
│   ├── antenna/main.cpp      # USB to ESP-NOW bridge
│   └── devices/corner_lamp/main.cpp
├── lib/device_protocol/      # Protocol.h for firmware and Protocol.json for Python
├── config/ai_tools.json      # Tool definitions sent to the model
├── data/                     # Local memory.json, chat_history.json and audio_output/
├── assets/                   # Local models/ and firmware/ binaries
├── experiments/              # eavesdropper.py plus local audio/ and esp32/ experiments
├── requirements.txt
└── .env                      # Local OpenRouter key
```

### System states

`main.py` is built around a small state machine:

| State | Meaning |
|---|---|
| `IDLE` | Waiting for the wake word |
| `LISTENING` | Receiving UDP audio, running VAD |
| `INPUT_READY` | Recording finished, ready for STT |
| `THINKING_SPEAKING` | LLM is responding while speech is generated and played |
| `SHUTDOWN` | Hardware failsafe triggered |

## Hardware

- **Host:** Raspberry Pi or any Linux machine (the serial port defaults to `/dev/ttyACM0`)
- **Voice node:** ESP32 with a microphone, speaker and wake-word firmware, streaming to the host over Wi-Fi
- **Antenna:** ESP32 connected over USB, running the ESP-NOW bridge firmware (`src/antenna/`), which reads `MAC|CODE\n` lines from serial
- **Devices:** ESP32-based switches, for example the corner lamp
- **Microphone (optional):** USB mic on the host for the double-snap trigger

## Getting started

### Prerequisites

- Python 3.10+
- An [OpenRouter](https://openrouter.ai) API key
- The ESP32 voice node and antenna flashed and on your network
- On Debian/Ubuntu/Raspberry Pi OS, PyAudio needs PortAudio: `sudo apt install portaudio19-dev`

### Installation

```bash
git clone <your-repo-url>
cd <your-repo-name>

python -m venv .venv
source .venv/bin/activate

python -m pip install -r requirements.txt
```

### Configuration

1. Create a `.env` file in the project root:

   ```env
   OPENROUTER_API_KEY=your_key_here
   ```

2. The AI creates `data/memory.json` on first use if it is missing. Keep existing memory and chat history private.

3. On a fresh checkout, create the local protocol files from the examples.

   ```bash
   cp -n lib/device_protocol/Protocol.example.json lib/device_protocol/Protocol.json
   cp -n lib/device_protocol/Protocol.example.h lib/device_protocol/Protocol.h
   ```

   Replace the placeholder MAC addresses in both copies. Use the antenna's MAC for `MAC_TRANSMITTER`. Keep shared addresses and command codes in sync. Git ignores both local copies.

4. Check the serial port in `run_device.py` (`PORT = '/dev/ttyACM0'`) and the antenna's baud rate (`115200`).

### Running

```bash
# Test the LLM + device control from the terminal
python src/host/ai.py

# Send a raw command to a device through the antenna
python src/host/run_device.py <MAC_ADDRESS> <COMMAND_CODE>

# Tune and test the double-snap detector
python experiments/eavesdropper.py

# Start the voice pipeline (UDP listener + VAD + audio server)
python src/host/main.py
```

### Ports

| Port | Protocol | Purpose |
|---|---|---|
| 5000 | UDP | Audio stream and control messages from the ESP32 |
| 5000 | TCP/HTTP | Serves generated WAV files to the ESP32 |

## Configuration reference

| Setting | File | Default | Description |
|---|---|---|---|
| `MODEL` | `ai.py` | `google/gemini-2.5-flash` | Any OpenRouter model that supports tool calling |
| `HISTORY_TTL` | `ai.py` | `1800` s | Chat history expires after this much inactivity |
| `HISTORY_MAX` | `ai.py` | `20` | Messages kept in short-term history |
| Memory limit | `ai.py` | `25` entries | Enforced through the system prompt |
| `vad.set_mode()` | `main.py` | `3` | VAD aggressiveness (0–3) |
| `MAX_SILENCE_FRAMES` | `main.py` | `50` (1.5 s) | Silence before the stream is closed |
| `VOLUME_THRESHOLD` | `eavesdropper.py` | `20000` | Snap sensitivity, needs tuning per mic |
| `MIN/MAX_TIME_WINDOW` | `eavesdropper.py` | `0.2 / 0.8` s | Allowed gap between the two snaps |

## Adding a new device

1. Add its MAC address and command codes to both files in `lib/device_protocol/`.
2. Add the new `action_id` values (for example `desk_power_on`) to the `trigger_smart_home` schema in `config/ai_tools.json`.
3. Add a matching branch to `execAction()` in `ai.py`.
4. Flash the device firmware so it understands the same command codes.

## Roadmap

- [x] ESP32 to host UDP audio streaming
- [x] Voice-activity detection and automatic end-of-speech
- [x] LLM tool calling with Gemini 2.5 Flash via OpenRouter
- [x] Persistent key/value memory and rolling chat history
- [x] ESP-NOW device control through a USB antenna
- [x] Double-snap trigger prototype
- [ ] Speech-to-text stage (save WAV, transcribe)
- [ ] Stream LLM output sentence by sentence into TTS and play it back on the ESP32
- [ ] Barge-in: interrupt the assistant mid-sentence and clear the ESP32 media queue
- [ ] Replace `subprocess` calls with in-process threaded device control
- [ ] Desk power control
- [ ] Hardware failsafe handling (`SHUTDOWN`)
- [ ] Wire the snap trigger into the main pipeline

## Tech stack

Python · WebRTC VAD · NumPy (FFT) · PyAudio · PySerial · OpenRouter API · Gemini 2.5 Flash · ESP32 · ESP-NOW · UDP/HTTP networking

