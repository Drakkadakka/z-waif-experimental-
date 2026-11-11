#!/usr/bin/env python3
"""
Voice Model Setup Script for Z-Waif

This script helps users configure voice models for RVC (Retrieval-based Voice Conversion).
It scans for available models, allows users to add custom models, and tests the configuration.
"""

import os
import sys
import json
from pathlib import Path
from utils.voice_config import VoiceConfigManager, VoiceModel

def print_banner():
    """Print the setup banner"""
    print("=" * 60)
    print("    Z-WAIF VOICE MODEL SETUP")
    print("=" * 60)
    print("Configure voice models for RVC voice conversion")
    print("=" * 60)

def scan_existing_models():
    """Scan for existing RVC models in the default directories"""
    print("\n🔍 Scanning for existing RVC models...")

    manager = VoiceConfigManager()
    manager.scan_rvc_models()

    models = manager.get_available_models()
    if models:
        print(f"✅ Found {len(models)} voice model(s):")
        for model in models:
            print(f"   • {model}")
    else:
        print("❌ No existing models found")

    return models

def add_custom_model():
    """Add a custom voice model"""
    print("\n📝 Adding custom voice model...")

    name = input("Enter model name: ").strip()
    if not name:
        print("❌ Model name cannot be empty")
        return

    model_path = input("Enter path to .pth model file: ").strip()
    if not model_path or not os.path.exists(model_path):
        print("❌ Invalid model path")
        return

    # Optional parameters
    index_path = input("Enter path to index file (optional): ").strip()
    if index_path and not os.path.exists(index_path):
        print("⚠️  Index file not found, continuing without it")
        index_path = None

    pitch = input("Enter pitch adjustment (default: 0): ").strip()
    pitch = int(pitch) if pitch.isdigit() else 0

    formant = input("Enter formant adjustment (default: 0.0): ").strip()
    formant = float(formant) if formant.replace('.', '').isdigit() else 0.0

    index_rate = input("Enter index rate (default: 0.0): ").strip()
    index_rate = float(index_rate) if index_rate.replace('.', '').isdigit() else 0.0

    try:
        manager = VoiceConfigManager()
        manager.add_model(
            name=name,
            model_path=model_path,
            index_path=index_path,
            pitch=pitch,
            formant=formant,
            index_rate=index_rate
        )
        print(f"✅ Successfully added voice model: {name}")
    except Exception as e:
        print(f"❌ Error adding model: {e}")

def test_rvc_connection():
    """Test RVC API connection"""
    print("\n🔌 Testing RVC connection...")

    manager = VoiceConfigManager()
    if manager.test_rvc_connection():
        print("✅ RVC API connection successful")
        return True
    else:
        print("❌ RVC API connection failed")
        print("   Make sure RVC is running on the correct port")
        print(f"   Current config: {manager.config.rvc_host}:{manager.config.rvc_port}")
        return False

def show_current_config():
    """Show current voice configuration"""
    print("\n📋 Current Voice Configuration:")
    print("-" * 40)

    manager = VoiceConfigManager()
    models = manager.get_available_models()

    print(f"Voice Conversion: {'Enabled' if manager.config.enabled else 'Disabled'}")
    print(f"RVC Host: {manager.config.rvc_host}")
    print(f"RVC Port: {manager.config.rvc_port}")
    print(f"Current Model: {manager.config.current_model or 'None'}")
    print(f"Available Models: {len(models)}")

    if models:
        print("\nModels:")
        for model in models:
            marker = " → " if model == manager.config.current_model else "   "
            print(f"{marker}{model}")

def select_model():
    """Select active voice model"""
    manager = VoiceConfigManager()
    models = manager.get_available_models()

    if not models:
        print("❌ No models available to select")
        return

    print("\n🎯 Select Voice Model:")
    print("-" * 30)
    for i, model in enumerate(models, 1):
        marker = " → " if model == manager.config.current_model else "   "
        print(f"{marker}{i}. {model}")

    while True:
        try:
            choice = input("\nEnter model number (or 'q' to cancel): ").strip()
            if choice.lower() == 'q':
                return

            index = int(choice) - 1
            if 0 <= index < len(models):
                selected_model = models[index]
                manager.set_current_model(selected_model)
                print(f"✅ Selected model: {selected_model}")
                break
            else:
                print("❌ Invalid selection")
        except ValueError:
            print("❌ Please enter a valid number")

def main_menu():
    """Main setup menu"""
    while True:
        print("\n" + "=" * 60)
        print("VOICE MODEL SETUP MENU")
        print("=" * 60)
        print("1. Scan for existing models")
        print("2. Add custom model")
        print("3. Select active model")
        print("4. Test RVC connection")
        print("5. Show current configuration")
        print("6. Exit")
        print("=" * 60)

        choice = input("Enter your choice (1-6): ").strip()

        if choice == '1':
            scan_existing_models()
        elif choice == '2':
            add_custom_model()
        elif choice == '3':
            select_model()
        elif choice == '4':
            test_rvc_connection()
        elif choice == '5':
            show_current_config()
        elif choice == '6':
            print("\n👋 Goodbye!")
            break
        else:
            print("❌ Invalid choice. Please try again.")

        input("\nPress Enter to continue...")

def main():
    """Main function"""
    try:
        print_banner()
        main_menu()
    except KeyboardInterrupt:
        print("\n\n👋 Setup interrupted by user")
    except Exception as e:
        print(f"\n❌ Setup error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
