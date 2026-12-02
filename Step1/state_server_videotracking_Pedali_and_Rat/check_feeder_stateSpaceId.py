#!/usr/bin/env python3
"""
Skript for verification available stateSpaceId on servere feeder
Shows all dostupnye identifikatory, including feeder
"""

from websocket import create_connection
import json
import sys

WEBSOCKET_URI = "ws://localhost:2025"

def get_all_stateSpaceIds():
    """Gets list of all available stateSpaceId values"""
    try:
        ws = create_connection(WEBSOCKET_URI, timeout=5)
        
        # Command 100 - receive list all available stateSpace
        command = {
            "command": 100,
            "tag": "check_stateSpace",
            "params": {}
        }
        
        ws.send(json.dumps(command))
        status = ws.recv()
        response = ws.recv()
        ws.close()
        
        data = json.loads(response)
        
        if data.get("status") == "success":
            stateSpaceList = data.get("message", {}).get("stateSpaceList", [])
            
            print("\n" + "="*60)
            print("AVAILABLE stateSpaceId on feeder server:")
            print("="*60)
            
            feeder_ids = []
            for stateSpace in stateSpaceList:
                stateSpaceId = stateSpace.get("stateSpaceId", "")
                description = stateSpace.get("description", "")
                
                print(f"\n  • {stateSpaceId}")
                if description:
                    print(f"    Opisanie: {description}")
                
                # Search feeder (feeder)
                if "feeder" in stateSpaceId.lower():
                    feeder_ids.append(stateSpaceId)
            
            print("\n" + "="*60)
            if feeder_ids:
                print("FOUND FEEDERS:")
                for feeder_id in feeder_ids:
                    print(f"  ✅ {feeder_id}")
            else:
                print("⚠️  Feeders not naydeny v list!")
            print("="*60 + "\n")
            
            return stateSpaceList
        else:
            print(f"Error: {data.get('status', 'unknown')}")
            return None
            
    except Exception as e:
        print(f"❌ Error connection: {e}")
        print(f"Proverte, that server feeder available by adresu: {WEBSOCKET_URI}")
        return None

if __name__ == "__main__":
    print(f"Connecting to feeder server: {WEBSOCKET_URI}")
    get_all_stateSpaceIds()
