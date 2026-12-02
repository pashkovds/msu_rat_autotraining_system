#!/usr/bin/env python3
"""View immediately several kamer s podpisyami."""

import cv2
import sys


DEFAULT_CAMERAS = [0, 2, 4, 6]


def open_cameras(camera_ids):
    opened = {}
    for cam_id in camera_ids:
        cap = cv2.VideoCapture(cam_id)
        if not cap.isOpened():
            print(f"❌ /dev/video{cam_id} unavailable")
            continue
        print(f"✅ /dev/video{cam_id} otkryta")
        opened[cam_id] = cap
    return opened


def draw_label(frame, text):
    cv2.putText(
        frame,
        text,
        (12, 30),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.9,
        (0, 255, 0),
        2,
        cv2.LINE_AA,
    )


def preview_cameras(camera_ids):
    caps = open_cameras(camera_ids)
    if not caps:
        print("Net available kamer for prosmotra.")
        return

    print("Nazhmi Q v lyubom window for vykhoda.")
    while True:
        for cam_id, cap in caps.items():
            ok, frame = cap.read()
            if not ok:
                continue
            draw_label(frame, f"/dev/video{cam_id}")
            cv2.imshow(f"camera-{cam_id}", frame)

        key = cv2.waitKey(1) & 0xFF
        if key in (ord("q"), ord("Q")):
            break

    for cap in caps.values():
        cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    camera_ids = DEFAULT_CAMERAS
    if len(sys.argv) > 1:
        camera_ids = [int(x) for x in sys.argv[1].split(",") if x.strip()]

    print("CAMERA TEST:", ", ".join(f"/dev/video{c}" for c in camera_ids))
    preview_cameras(camera_ids)
