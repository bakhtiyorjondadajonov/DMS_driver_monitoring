#!/usr/bin/env python3
"""Quick test script to verify WebSocket telemetry streaming."""

import asyncio
import json

import websockets


async def main():
    print("Connecting to ws://localhost:8000/ws/live ...")
    async with websockets.connect("ws://localhost:8000/ws/live") as ws:
        print("Connected! Receiving 10 messages:\n")
        for i in range(10):
            msg = await ws.recv()
            data = json.loads(msg)
            face = data.get("face_detected", False)
            frame = data.get("frame_seq", "?")
            identity = data.get("identity", "N/A")
            safety = data.get("safety_state", "N/A")
            print(f"  [{i+1}/10] Frame {frame}: face={face}, identity={identity}, safety={safety}")
    print("\nDone!")


if __name__ == "__main__":
    asyncio.run(main())
