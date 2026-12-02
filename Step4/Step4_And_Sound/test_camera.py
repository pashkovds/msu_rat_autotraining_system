#!/usr/bin/env python3
"""
Prostoy skript for verification dostupnosti kamery
"""
import cv2
import sys
import os

def test_camera(device_number):
    """Testiruet dostupnost kamery"""
    print(f"Checking camera {device_number}...")
    
    cap = cv2.VideoCapture(int(device_number))
    
    if not cap.isOpened():
        print(f"❌ Kamera {device_number} NOT DOSTUPNA")
        return False
    
    print(f"✅ Kamera {device_number} otkryta successfully")
    
    # Probuem read frame
    ret, frame = cap.read()
    if not ret:
        print(f"⚠️  Kamera {device_number} otkryta, no not can read kadry")
        cap.release()
        return False
    
    print(f"✅ Kamera {device_number} can read kadry")
    print(f"   Size frame: {frame.shape[1]}x{frame.shape[0]}")
    
    # Check resolution
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    width = cap.get(cv2.CAP_PROP_FRAME_WIDTH)
    height = cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
    print(f"   Set resolution: {int(width)}x{int(height)}")
    
    cap.release()
    return True

if __name__ == "__main__":
    # Check kamery from docker-compose.yaml
    cameras_to_test = [4]
    
    if len(sys.argv) > 1:
        cameras_to_test = [int(sys.argv[1])]
    
    print("=" * 50)
    print("CAMERA TEST")
    print("=" * 50)
    
    for cam_num in cameras_to_test:
        test_camera(cam_num)
        print()
    
    print("=" * 50)
