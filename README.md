# ASSistant — JARVIS Wake Word System

Ultra-low-battery voice-activated automation for Arch Linux + Hyprland.

Say **"Hey Jarvis"** (customizable) and your entire workspace builds itself:  
Firefox on workspace 1, Kitty+tmux on the special workspace, and whatever else you configure.

## Quick Start

```bash
# 1. Install the systemd service
mkdir -p ~/.config/systemd/user
ln -sf ~/Viscous/ASSistant/systemd/jarvis.service ~/.config/systemd/user/jarvis.service

# 2. Enable and start
systemctl --user daemon-reload
systemctl --user enable --now jarvis.service

# 3. Check logs
journalctl --user -u jarvis.service -f
```

## Configuration

Edit `config.yaml` to customize:
- **Wake word model** — built-in or custom `.onnx`
- **Apps & workspaces** — which apps launch where
- **Detection threshold** — sensitivity tuning
- **Notifications** — enable/disable desktop alerts

## Manual Run (for testing)

```bash
source .venv/bin/activate
python -m jarvis.listener
# Or with a custom config:
python -m jarvis.listener -c /path/to/config.yaml
```

## Project Structure

```
ASSistant/
├── config.yaml          # User configuration
├── jarvis/
│   ├── listener.py      # Wake word audio loop
│   ├── executor.py      # Cross-platform app launcher
│   ├── config.py        # YAML config loader
│   └── utils.py         # WM detection, process checks
├── models/              # Custom .onnx wake word models
├── sounds/              # Audio feedback files
└── systemd/
    └── jarvis.service   # Systemd user service
```

## Battery Impact

| Metric | Value |
|---|---|
| CPU (idle) | ~1-3% |
| RAM | ~30-50 MB |
| Battery drain | < 0.5W |

## Roadmap

- **Phase 2**: AI integration (Groq Whisper + LLM + Piper TTS)
- **Phase 3**: Cross-platform support (Windows, macOS)
