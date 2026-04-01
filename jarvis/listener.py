"""
jarvis.listener — Ultra-low-battery openWakeWord listener.

Main entrypoint for the JARVIS wake word system.
Runs an audio capture loop with:
  - Automatic audio device reconnection (laptop lid close, BT headset swap)
  - Cooldown after trigger (prevents double-fires)
  - Minimal CPU: processes tiny 80ms frames, instantly discards non-matches
"""

import argparse
import os
import struct
import sys
import time

import pyaudio
from openwakeword.model import Model

from jarvis.config import load_config
from jarvis.executor import execute_actions


# openWakeWord constants
SAMPLE_RATE = 16000
CHUNK_SIZE = 1280  # 80ms of audio at 16kHz, exactly what openWakeWord expects


def _open_audio_stream(pa: pyaudio.PyAudio) -> pyaudio.Stream:
    """Open a mono 16kHz audio input stream."""
    return pa.open(
        rate=SAMPLE_RATE,
        channels=1,
        format=pyaudio.paInt16,
        input=True,
        frames_per_buffer=CHUNK_SIZE,
    )


def _audio_loop(config: dict):
    """
    Core audio loop with reconnection logic.

    This function never returns under normal operation.
    It will keep retrying if the audio device disappears.
    """
    # Load wake word model
    model_name = config["wake_word"]["model"]
    threshold = config["wake_word"]["threshold"]
    cooldown = config["wake_word"]["cooldown"]
    retry_attempts = config["audio"]["retry_attempts"]
    retry_backoff = config["audio"]["retry_backoff"]

    # Determine if model_name is a file path or a built-in model name
    if os.path.isfile(model_name):
        print(f"[JARVIS] Loading custom wake word model: {model_name}")
        oww_model = Model(wakeword_models=[model_name], inference_framework="onnx")
    else:
        print(f"[JARVIS] Loading built-in wake word model: {model_name}")
        oww_model = Model(wakeword_models=[model_name], inference_framework="onnx")

    pa = pyaudio.PyAudio()
    audio_stream = None
    consecutive_failures = 0

    print("[JARVIS] Iron Man Protocol active. Listening...")

    while True:
        try:
            # --- Attempt to open / reopen audio stream ---
            if audio_stream is None or not audio_stream.is_active():
                if audio_stream is not None:
                    try:
                        audio_stream.close()
                    except Exception:
                        pass

                audio_stream = _open_audio_stream(pa)
                consecutive_failures = 0
                print("[JARVIS] Audio stream opened successfully.")

            # --- Read one frame ---
            pcm = audio_stream.read(CHUNK_SIZE, exception_on_overflow=False)

            # --- Feed to openWakeWord ---
            # openWakeWord expects numpy-like int16 data; we pass raw PCM bytes
            import numpy as np
            audio_data = np.frombuffer(pcm, dtype=np.int16)

            prediction = oww_model.predict(audio_data)

            # Check if any model's score exceeds the threshold
            for model_key, score in oww_model.prediction_buffer.items():
                latest_score = score[-1] if len(score) > 0 else 0.0

                if latest_score >= threshold:
                    print(
                        f"[JARVIS] Wake word detected! "
                        f"(model={model_key}, score={latest_score:.3f})"
                    )

                    # Reset the prediction buffer to prevent re-triggering
                    oww_model.reset()

                    # Execute the configured actions
                    execute_actions(config)

                    # Cooldown: keep reading audio but ignore it
                    print(f"[JARVIS] Cooldown {cooldown}s...")
                    time.sleep(cooldown)

                    # Flush any buffered audio from during cooldown
                    if audio_stream.is_active():
                        try:
                            for _ in range(int(cooldown * SAMPLE_RATE / CHUNK_SIZE)):
                                audio_stream.read(CHUNK_SIZE, exception_on_overflow=False)
                        except Exception:
                            pass

                    print("[JARVIS] Listening again...")
                    break  # Break inner for-loop, continue outer while-loop

        except (IOError, OSError) as e:
            # Audio device disconnected (lid close, BT headset removed, PipeWire restart)
            consecutive_failures += 1
            backoff = min(retry_backoff * (2 ** consecutive_failures), 30)

            if consecutive_failures > retry_attempts:
                print(
                    f"[JARVIS] Audio device lost after {retry_attempts} retries. "
                    f"Reinitializing PyAudio..."
                )
                try:
                    pa.terminate()
                except Exception:
                    pass
                pa = pyaudio.PyAudio()
                consecutive_failures = 0

            print(f"[JARVIS] Audio error: {e}. Retrying in {backoff:.1f}s...")
            audio_stream = None
            time.sleep(backoff)

        except KeyboardInterrupt:
            print("\n[JARVIS] Shutting down protocols...")
            break

        except Exception as e:
            print(f"[JARVIS] Unexpected error: {e}")
            time.sleep(2)

    # Cleanup
    if audio_stream is not None:
        try:
            audio_stream.close()
        except Exception:
            pass
    pa.terminate()
    print("[JARVIS] Shutdown complete.")


def main():
    """CLI entrypoint."""
    parser = argparse.ArgumentParser(description="JARVIS Wake Word Listener")
    parser.add_argument(
        "-c", "--config",
        default=None,
        help="Path to config.yaml (default: ./config.yaml)",
    )
    args = parser.parse_args()

    config = load_config(args.config)
    _audio_loop(config)


if __name__ == "__main__":
    main()
