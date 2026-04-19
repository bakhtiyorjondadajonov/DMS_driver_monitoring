#!/usr/bin/env python3
"""Performance benchmark for the DMS pipeline.

Measures FPS, latency, embedding time, and memory usage.

Usage:
    python scripts/benchmark.py --clip tests/fixtures/alert_driving.mp4
    python scripts/benchmark.py --live --duration 30
"""

from __future__ import annotations

import argparse
import os
import sys
import time

import psutil


def main() -> None:
    parser = argparse.ArgumentParser(description="DMS Performance Benchmark")
    parser.add_argument("--clip", type=str, help="Path to video file")
    parser.add_argument("--live", action="store_true", help="Use live webcam")
    parser.add_argument("--duration", type=int, default=30, help="Seconds to run (live mode)")
    parser.add_argument("--no-identity", action="store_true", help="Skip identity recognition")
    args = parser.parse_args()

    if not args.clip and not args.live:
        print("Error: specify --clip <path> or --live")
        sys.exit(1)

    # Setup environment
    if args.clip:
        os.environ["DMS_PLATFORM"] = "file"
        os.environ["CAMERA_SOURCE"] = args.clip
    else:
        os.environ["DMS_PLATFORM"] = "desktop"

    from dms.config import reset_settings

    reset_settings()

    from dms.estimator import (
        DriverState,
        EarEstimator,
        GazeEstimator,
        HeadPoseEstimator,
        OcclusionDetector,
        compute_attention,
    )
    from dms.hal import get_platform
    from dms.perception import FaceMeshPipeline

    platform = get_platform()
    camera = platform.camera

    if not camera.is_opened():
        print("Error: Could not open camera")
        sys.exit(1)

    pipeline = FaceMeshPipeline()
    ear_est = EarEstimator()
    gaze_est = GazeEstimator()
    head_est = HeadPoseEstimator()
    occlusion_det = OcclusionDetector()

    # Identity (optional)
    embedder = None
    matcher = None
    enrolled_users = []
    if not args.no_identity:
        try:
            from dms.identity import FaceEmbedder, IdentityMatcher, UserStore

            store = UserStore()
            enrolled_users = store.get_all_users()
            store.close()
            embedder = FaceEmbedder()
            from dms.config import get_settings

            settings = get_settings()
            matcher = IdentityMatcher(
                match_threshold=settings.recognition.confidence_match,
                pending_threshold=settings.recognition.confidence_pending,
            )
        except Exception as e:
            print(f"Identity skipped: {e}")

    process = psutil.Process()
    ram_start = process.memory_info().rss / 1024 / 1024

    # Metrics
    frame_count = 0
    frame_times: list[float] = []
    embedding_times: list[float] = []
    ram_samples: list[float] = []
    start_time = time.monotonic()

    contexts = [camera, pipeline]
    if embedder:
        contexts.append(embedder)

    print("Running benchmark...")
    print(f"  Mode: {'clip' if args.clip else 'live'}")
    print(f"  Identity: {'enabled' if embedder else 'disabled'}")
    print(f"  Enrolled users: {len(enrolled_users)}")
    print()

    # Enter context managers manually for optional embedder
    camera.__enter__()
    pipeline.__enter__()
    if embedder:
        embedder.__enter__()
    try:
        while True:
            t0 = time.monotonic()

            frame = camera.read()
            if frame is None:
                break

            if args.live and (time.monotonic() - start_time) > args.duration:
                break

            frame_count += 1
            h, w = frame.shape[:2]

            # Perception
            result = pipeline.process(frame)
            driver = result.driver

            if driver:
                # Estimators
                ear = ear_est.update(driver)
                gaze = gaze_est.update(driver)
                head = head_est.update(driver, w, h)
                occlusion_det.update(driver)

                state = DriverState(ear=ear, gaze=gaze, head_pose=head)
                compute_attention(state)

                # Identity (every 15th frame)
                if embedder and frame_count % 15 == 0 and enrolled_users:
                    t_emb = time.monotonic()
                    emb = embedder.compute_single(frame)
                    embedding_times.append(time.monotonic() - t_emb)
                    if emb and matcher:
                        matcher.match(emb, enrolled_users)

            frame_times.append(time.monotonic() - t0)

            # RAM sample every second
            if frame_count % 30 == 0:
                ram_samples.append(process.memory_info().rss / 1024 / 1024)

            # Progress
            if frame_count % 100 == 0:
                elapsed = time.monotonic() - start_time
                fps = frame_count / elapsed
                print(f"  Frame {frame_count}: {fps:.1f} FPS", end="\r")
    finally:
        if embedder:
            embedder.__exit__(None, None, None)
        pipeline.__exit__(None, None, None)
        camera.__exit__(None, None, None)

    elapsed = time.monotonic() - start_time
    ram_end = process.memory_info().rss / 1024 / 1024

    # Results
    print("\n")
    print("=" * 60)
    print("DMS BENCHMARK RESULTS")
    print("=" * 60)
    print(f"  Total frames:        {frame_count}")
    print(f"  Duration:            {elapsed:.1f}s")
    print(f"  Average FPS:         {frame_count / elapsed:.1f}")
    print()

    if frame_times:
        avg_latency = sum(frame_times) / len(frame_times) * 1000
        p95_latency = sorted(frame_times)[int(len(frame_times) * 0.95)] * 1000
        max_latency = max(frame_times) * 1000
        print(f"  Avg frame latency:   {avg_latency:.1f}ms")
        print(f"  P95 frame latency:   {p95_latency:.1f}ms")
        print(f"  Max frame latency:   {max_latency:.1f}ms")
    print()

    if embedding_times:
        avg_emb = sum(embedding_times) / len(embedding_times) * 1000
        max_emb = max(embedding_times) * 1000
        print(f"  Avg embedding time:  {avg_emb:.1f}ms")
        print(f"  Max embedding time:  {max_emb:.1f}ms")
        print(f"  Embedding calls:     {len(embedding_times)}")
    else:
        print("  Embedding time:      N/A (no identity or no face)")
    print()

    print(f"  RAM at start:        {ram_start:.0f} MB")
    print(f"  RAM at end:          {ram_end:.0f} MB")
    print(f"  RAM growth:          {ram_end - ram_start:.0f} MB")
    if ram_samples:
        print(f"  Peak RAM:            {max(ram_samples):.0f} MB")
    print()

    # Pass/Fail
    fps = frame_count / elapsed if elapsed > 0 else 0
    checks = []
    checks.append(("FPS >= 15", fps >= 15))
    if frame_times:
        checks.append(("Avg latency <= 100ms", avg_latency <= 100))
    if embedding_times:
        checks.append(("Avg embedding <= 300ms", avg_emb <= 300))
    checks.append(("Peak RAM < 1500 MB", ram_end < 1500))

    print("PASS/FAIL:")
    all_pass = True
    for name, passed in checks:
        status = "PASS" if passed else "FAIL"
        print(f"  [{status}] {name}")
        if not passed:
            all_pass = False
    print()
    print("OVERALL:", "PASS" if all_pass else "FAIL")


if __name__ == "__main__":
    main()
