#!/usr/bin/env python3
"""
Test script for feeder verification
Checks WebSocket connection and sends a test command
"""
import os
import json
import time
from websocket import create_connection

WEBSOCKET_URI = os.getenv("WEBSOCKET_URI", "ws://localhost:2025")

def test_feeder_connection():
    """Feeder connection test"""
    print(f"[TEST] Checking feeder connection: {WEBSOCKET_URI}")
    
    try:
        print("[TEST] Connection attempt...")
        ws = create_connection(WEBSOCKET_URI, timeout=5)
        print("[TEST] ✅ Connection established successfully!")
        
        # Build test command
        dict_command = {
            "command": 103,
            "tag": "rat_experiment_test",
            "params": {
                "events": [
                    {
                        "stateSpaceId": "feeder1",
                        "eventId": "0->1"
                    }
                ]
            }
        }
        
        command = json.dumps(dict_command)
        print(f"[TEST] Sending command: {command}")
        
        ws.send(command)
        time.sleep(0.5)
        
        # Try to receive a response (if present)
        try:
            result = ws.recv()
            print(f"[TEST] ✅ Received response from feeder: {result}")
        except:
            print("[TEST] No response from feeder received (normal if feeder does not send replies)")
        
        ws.close()
        print("[TEST] ✅ Command sent successfully!")
        return True
        
    except Exception as e:
        print(f"[TEST] ❌ ERROR: {e}")
        print(f"[TEST] Error type: {type(e).__name__}")
        return False

if __name__ == "__main__":
    print("=" * 60)
    print("FEEDER CONNECTION TEST")
    print("=" * 60)
    success = test_feeder_connection()
    print("=" * 60)
    if success:
        print("RESULT: ✅ Feeder available and command sent")
    else:
        print("RESULT: ❌ Feeder unavailable or an error occurred")
    print("=" * 60)
