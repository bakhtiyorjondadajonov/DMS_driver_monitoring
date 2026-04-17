#!/usr/bin/env python3
"""Generate WAV alert sound files for DMS."""

from __future__ import annotations

import math
import struct
import wave
from pathlib import Path

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets" / "sounds"


def generate_wav(
    filepath: Path,
    frequency_hz: float,
    duration_s: float,
    sample_rate: int = 44100,
    amplitude: float = 0.7,
    *,
    pulse_count: int = 1,
    pulse_gap_s: float = 0.15,
) -> None:
    """Generate a sine-wave WAV file, optionally pulsed."""
    samples: list[int] = []
    for pulse in range(pulse_count):
        n_samples = int(sample_rate * duration_s)
        fade = int(0.02 * sample_rate)
        for i in range(n_samples):
            envelope = 1.0
            if i < fade:
                envelope = i / fade
            elif i > n_samples - fade:
                envelope = (n_samples - i) / fade
            value = amplitude * envelope * math.sin(2 * math.pi * frequency_hz * i / sample_rate)
            samples.append(int(value * 32767))

        if pulse < pulse_count - 1:
            samples.extend([0] * int(sample_rate * pulse_gap_s))

    filepath.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(filepath), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(struct.pack(f"<{len(samples)}h", *samples))

    print(f"  Created: {filepath} ({len(samples) / sample_rate:.2f}s)")


def main() -> None:
    """Generate all DMS alert sounds."""
    print(f"Generating sounds in {ASSETS_DIR}")

    generate_wav(ASSETS_DIR / "drowsy_beep.wav", 880, 0.3)
    generate_wav(
        ASSETS_DIR / "microsleep_alarm.wav",
        1200,
        0.2,
        pulse_count=4,
        pulse_gap_s=0.1,
    )

    print("Done!")


if __name__ == "__main__":
    main()
