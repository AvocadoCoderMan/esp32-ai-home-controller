# Voice-Controlled Smart Home

A DIY assistant for a Raspberry Pi with 4 GB of RAM. The goal is to say “Hey Billy”, ask for something like “turn on the corner lamp”, and hear a reply through the Pi's audio output.

**Current status.** Billy detects the wake word locally, sends one spoken request to Groq Whisper, then sends the transcript and recent conversation to OpenRouter. The terminal prints the reply and tool calls. Lamp requests send real commands when the antenna is connected. Speech output is planned.

## Planned voice flow

```mermaid
flowchart TD
    MIC["Ubuntu microphone or USB reSpeaker Lite"] --> WAKE["Local wake-word detection"]
    WAKE --> REC["Record until speech ends"]
    REC --> STT["Groq Whisper"]
    STT --> AI["ai.py"]
    AI <--> LLM["DeepSeek V4.1 Flash 1214 via OpenRouter"]
    AI --> OUT["Terminal reply"]
    AI -.-> TTS["Text to speech"]
    TTS --> SPK["Local speakers"]
    AI --> DEV["device_bridge.py"]
    DEV -->|USB serial| ANT["ESP32 antenna"]
    ANT -->|ESP-NOW| LAMP["Corner lamp"]
```

The Python host keeps one microphone stream open and checks for the wake word. After a match it records the request and uses WebRTC voice activity detection (VAD) to find the end of speech. The target audio format is 16 kHz, 16-bit mono PCM.

The ESP32 antenna handles device commands only. Microphone capture and playback use the host's audio devices.

## What works today

- **Conversation.** `src/host/ai.py` calls DeepSeek V4.1 Flash 1214 via [OpenRouter](https://openrouter.ai). It keeps the last 20 messages in RAM. A restart or 30 minutes of inactivity starts a fresh conversation.
- **Corner lamp.** `device_bridge.py` sends a destination MAC address and command code to the antenna over USB serial. The antenna forwards the command over ESP-NOW. The receiver moves a servo.

## Project structure

```
.
├── src/
│   ├── host/                 # Python host for Ubuntu and Raspberry Pi OS
│   ├── antenna/main.cpp      # USB to ESP-NOW bridge
│   └── devices/corner_lamp/main.cpp
├── lib/device_protocol/      # Protocol.h for firmware and Protocol.json for Python
├── config/ai_tools.json      # Lamp and test tool definitions
├── data/                     # Local memory.json, chat_history.json and audio_output/
├── assets/                   # Local models/ and firmware/ binaries
├── requirements.txt
└── .env                      # Local Groq and OpenRouter keys
```

## Development setup

- **Ubuntu** — Use the default microphone and speakers for development. No ESP32 hardware or API key is needed to test microphone capture.
- **Raspberry Pi** — Use the reSpeaker Lite in USB audio mode for input and select a local output for playback.
- **Device control** — Connect the ESP32 antenna over USB and flash the lamp receiver separately.

### Installation

Use Python 3.11 and run these commands from the repository root on Ubuntu or Raspberry Pi OS.

```bash
sudo apt install portaudio19-dev python3-venv python3-dev
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

### Test Hey Billy

Place your custom `hey_billy.onnx` in `assets/models/`. Copy the two feature models from your development machine or download them once from openWakeWord. All three are excluded from Git.

```bash
mkdir -p assets/models
for model in melspectrogram embedding_model; do
    curl -fsSL "https://github.com/dscripka/openWakeWord/releases/download/v0.5.1/$model.onnx" -o "assets/models/$model.onnx"
done
```

Set both keys in the project root’s `.env` file.

```env
GROQ_API_KEY=your_groq_key
OPENROUTER_API_KEY=your_openrouter_key
```

Run `python src/host/main.py` from the project root and say “Hey Billy”. Wait for the prompt, speak a short request and pause. After each reply, you have 5 seconds to start a follow-up without repeating the wake word. Nearby speech during that window can also trigger a request. Silence returns Billy to waiting for “Hey Billy”. Press Ctrl+C to stop.

The recorder waits up to 5 seconds for speech. It stops after 1.2 seconds of non-speech or 20 seconds of recording. Only a detected request is sent to Groq as an in-memory WAV. No new audio file is written to disk. The microphone pauses during transcription and AI requests and resumes after the reply.

The detector processes 80 ms chunks of 16 kHz mono audio locally. It starts with a score threshold of 0.5 and suppresses repeat detections for about 1.5 seconds. Adjust these in `src/host/audio/wake_word.py` after testing your microphone.

### Device configuration for voice and direct control

1. On a fresh checkout, create the local protocol files from the examples.

   ```bash
   cp -n lib/device_protocol/Protocol.example.json lib/device_protocol/Protocol.json
   cp -n lib/device_protocol/Protocol.example.h lib/device_protocol/Protocol.h
   ```

   Replace the placeholder MAC addresses in both copies. Use the antenna's MAC for `MAC_TRANSMITTER`. Keep shared addresses and command codes in sync. Git ignores both local copies.

2. Check the serial port in `device_bridge.py` (`PORT = '/dev/ttyACM0'`) and the antenna's baud rate (`115200`).

### Firmware checks

The antenna accepts newline-terminated commands such as `02:00:00:00:00:02|1`. It rejects invalid MAC addresses, group addresses, oversized lines and codes outside 0–255. Setup, peer registration and send errors go to the serial console. The Python bridge does not read them yet.

The lamp accepts a single on/off byte from the configured sender address. If several commands arrive before the servo loop runs, the latest valid position wins. ESP-NOW encryption is disabled, so the sender address check alone cannot authenticate a command.

Run the parser tests on Linux without an ESP32:

```bash
g++ -std=c++11 -Wall -Wextra tests/antenna_command.cpp -o /tmp/billy-command-test
/tmp/billy-command-test
```

### Direct device control

To send a device command directly, run `python src/host/device_bridge.py <MAC_ADDRESS> <COMMAND_CODE>` with values from your local protocol file.

## Configuration reference

| Setting | File | Default | Description |
|---|---|---|---|
| `MODEL` | `ai.py` | `deepseek/deepseek-v4.1-flash-20261214` | OpenRouter chat model |
| `HISTORY_TTL` | `ai.py` | `1800` s | Chat history expires after this much inactivity |
| `HISTORY_MAX` | `ai.py` | `20` | Messages kept in short-term history |

## Device tools

Billy sends the definitions in `config/ai_tools.json` to OpenRouter. Say “test action” to request `testaction` or “turn on the corner lamp” to request `trigger_smart_home`. The terminal shows the requested function and JSON arguments, or `Tool call: none` for ordinary replies. The test runs locally. Lamp commands open the serial port on first use and wait two seconds for the antenna to boot. Subsequent requests reuse that connection. A successful write confirms only that the host wrote the packet to serial. The lamp does not send an acknowledgement. Billy sends all tool results together in one follow-up request with further tool calls disabled. Ordinary replies use one OpenRouter request.

## Roadmap

- [ ] Record and play back a short WAV using the default Ubuntu microphone and speakers.
- [x] Test local wake-word detection with `hey_billy.onnx`.
- [x] Use VAD to detect the end of speech and retain the full recording for transcription.
- [x] Send the in-memory WAV to Groq Whisper.
- [x] Pass the transcript to `ai.handle()` and print the reply.
- [ ] Verify lamp commands on hardware and add receiver acknowledgements.
- [ ] Return the assistant's reply, synthesize speech and play it locally.
- [ ] Verify the complete loop on the Raspberry Pi with the USB reSpeaker Lite.
- [ ] Support interrupting a spoken reply.
- [ ] Implement desk power control.
