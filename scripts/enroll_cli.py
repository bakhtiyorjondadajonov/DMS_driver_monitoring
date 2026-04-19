#!/usr/bin/env python3
"""CLI tool to enroll a user with webcam photos.

Usage:
    python scripts/enroll_cli.py --name "John" --role owner --photos 5
"""

from __future__ import annotations

import argparse
import sys
import time


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Enroll a user in the DMS face recognition system",
    )
    parser.add_argument("--name", required=True, help="User's display name")
    parser.add_argument(
        "--role",
        required=True,
        choices=["owner", "family", "friend", "other"],
        help="User's role",
    )
    parser.add_argument("--photos", type=int, default=5, help="Number of photos to capture")
    parser.add_argument("--db", type=str, default=None, help="Path to users.db")
    args = parser.parse_args()

    import cv2

    from dms.identity.embedder import FaceEmbedder
    from dms.identity.schemas import UserRole
    from dms.identity.store import UserStore

    db_path = None
    if args.db:
        from pathlib import Path

        db_path = Path(args.db)

    store = UserStore(db_path)
    embedder = FaceEmbedder()

    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("Error: Could not open webcam")
        sys.exit(1)

    prompts = [
        "Look straight at the camera",
        "Turn slightly to the LEFT",
        "Turn slightly to the RIGHT",
        "Tilt your head slightly UP",
        "Look straight again (final photo)",
    ]

    embeddings: list[list[float]] = []
    photo_count = min(args.photos, len(prompts))

    print(f"\nEnrolling: {args.name} (role: {args.role})")
    print(f"Taking {photo_count} photos. Press SPACE to capture, Q to quit.\n")

    with embedder:
        for i in range(photo_count):
            prompt = prompts[i] if i < len(prompts) else f"Photo {i + 1}"
            print(f"  [{i + 1}/{photo_count}] {prompt}")

            captured = False
            while not captured:
                ret, frame = cap.read()
                if not ret:
                    print("Error: Camera read failed")
                    break

                display = frame.copy()
                h, w = display.shape[:2]
                cv2.putText(
                    display,
                    f"[{i + 1}/{photo_count}] {prompt}",
                    (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (0, 255, 0),
                    2,
                )
                cv2.putText(
                    display,
                    "SPACE = capture | Q = quit",
                    (10, h - 15),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (200, 200, 200),
                    1,
                )
                cv2.imshow("DMS Enrollment", display)

                key = cv2.waitKey(1) & 0xFF
                if key == ord(" "):
                    # Compute embedding
                    emb = embedder.compute_single(frame)
                    if emb is None:
                        print("    No face detected — try again")
                        continue

                    embeddings.append(emb)
                    print(f"    Captured! (embedding dim: {len(emb)})")
                    captured = True
                    time.sleep(0.5)  # Brief pause between captures

                elif key == ord("q"):
                    print("\nEnrollment cancelled.")
                    cap.release()
                    cv2.destroyAllWindows()
                    store.close()
                    sys.exit(0)

    cap.release()
    cv2.destroyAllWindows()

    if len(embeddings) < 2:
        print("\nNeed at least 2 photos. Enrollment failed.")
        store.close()
        sys.exit(1)

    # Compute centroid quality (average pairwise similarity)
    from dms.identity.matcher import _cosine_similarity

    if len(embeddings) >= 2:
        sims = []
        for i in range(len(embeddings)):
            for j in range(i + 1, len(embeddings)):
                sims.append(_cosine_similarity(embeddings[i], embeddings[j]))
        avg_sim = sum(sims) / len(sims)
    else:
        avg_sim = 1.0

    role = UserRole(args.role)
    user = store.enroll(args.name, role, embeddings)
    store.close()

    print(f"\nEnrolled: {user.name}")
    print(f"  User ID: {user.user_id}")
    print(f"  Role: {user.role}")
    print(f"  Embeddings: {len(embeddings)}")
    print(f"  Centroid quality: {avg_sim:.4f}")
    print("  (Quality > 0.90 is good, > 0.95 is excellent)")


if __name__ == "__main__":
    main()
