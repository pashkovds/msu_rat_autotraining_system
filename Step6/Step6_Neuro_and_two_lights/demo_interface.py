#!/usr/bin/env python3
"""
Demo script for experiment input and statistics saving
"""

import os
import json
from datetime import datetime

def demo_request_experiment_info():
    """Demo function to request metadata"""
    print("\n" + "="*60)
    print("DEMO: EXPERIMENT SETUP")
    print("="*60)
    print()
    print("At startup you will see:")
    print()
    print("="*60)
    print("EXPERIMENT SETUP")
    print("="*60)
    print()
    
    # Simulate work with environment variables
    print("Option 1: Use environment variables")
    print("-" * 60)
    os.environ['RESEARCHER_NAME'] = 'Ivanov'
    os.environ['RAT_NUMBER'] = '5'
    os.environ['EXPERIMENT_DURATION_MINUTES'] = '20'
    
    researcher_name = os.getenv("RESEARCHER_NAME", "").strip()
    rat_number = os.getenv("RAT_NUMBER", "").strip()
    duration_str = os.getenv("EXPERIMENT_DURATION_MINUTES", "").strip()
    
    if researcher_name:
        print(f"Surname (from environment variable): {researcher_name}")
    if rat_number:
        print(f"Rat number (from environment variable): {rat_number}")
    if duration_str:
        print(f"Experiment duration (from environment variable): {duration_str} minutes")
    
    print()
    print("="*60)
    print(f"✅ Experiment configured:")
    print(f"   Researcher: {researcher_name}")
    print(f"   Rat number: {rat_number}")
    print(f"   Duration: {duration_str} minutes")
    print("="*60)
    print()
    
    print("\nOption 2: Interactive input (if variables are not set)")
    print("-" * 60)
    print("Enter your surname: Petrov")
    print("Enter rat number: 3")
    print("Enter desired experiment duration in minutes (default 10): 15")
    print()
    print("="*60)
    print(f"✅ Experiment configured:")
    print(f"   Researcher: Petrov")
    print(f"   Rat number: 3")
    print(f"   Duration: 15 minutes")
    print("="*60)
    print()

def demo_save_statistics():
    """Demo statistics saving"""
    print("\n" + "="*60)
    print("DEMO: SAVE RESULTS")
    print("="*60)
    print()
    
    # Simulate data experiment
    researcher_name = "Ivanov"
    rat_number = "5"
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Build name file
    researcher_safe = researcher_name.replace(" ", "_")
    rat_safe = rat_number.replace(" ", "_")
    filename = f"{researcher_safe}_rat{rat_safe}_{timestamp}.json"
    
    print(f"Filename: {filename}")
    print(f"Path: ./results/{filename}")
    print()
    
    # Example statistics data
    stats_data = {
        "researcher_name": researcher_name,
        "rat_number": rat_number,
        "experiment_duration_minutes": 20.0,
        "start_time": "2026-02-02T17:30:00",
        "end_time": "2026-02-02T17:50:00",
        "feeder_approaches": 5,
        "left_pedal_approaches": 10,
        "right_pedal_approaches": 8,
        "total_approaches": 23
    }
    
    print("File contents (JSON):")
    print(json.dumps(stats_data, ensure_ascii=False, indent=2))
    print()
    
    print("="*60)
    print("EXPERIMENT RESULTS SAVED")
    print("="*60)
    print(f"File: ./results/{filename}")
    print(f"Researcher: {researcher_name}")
    print(f"Rat number: {rat_number}")
    print(f"Approaches to feeder: {stats_data['feeder_approaches']}")
    print(f"Approaches to left pedal: {stats_data['left_pedal_approaches']}")
    print(f"Approaches to right pedal: {stats_data['right_pedal_approaches']}")
    print(f"Total approaches: {stats_data['total_approaches']}")
    print("="*60)
    print()

def demo_usage_examples():
    """Usage examples"""
    print("\n" + "="*60)
    print("USAGE EXAMPLES")
    print("="*60)
    print()
    
    print("1. Run with environment variables:")
    print("-" * 60)
    print("RESEARCHER_NAME='Ivanov' RAT_NUMBER='5' EXPERIMENT_DURATION_MINUTES='20' \\")
    print("  docker compose up state-server-videotrack-0")
    print()
    
    print("2. Run with interactive input:")
    print("-" * 60)
    print("docker compose up state-server-videotrack-0")
    print("# Program will prompt for input at startup")
    print()
    
    print("3. View results:")
    print("-" * 60)
    print("ls -lh ./results/")
    print("cat ./results/Ivanov_rat5_20260202_173000.json")
    print()

if __name__ == "__main__":
    demo_request_experiment_info()
    demo_save_statistics()
    demo_usage_examples()
    
    print("\n" + "="*60)
    print("DONE! Interface is ready to use.")
    print("="*60)
