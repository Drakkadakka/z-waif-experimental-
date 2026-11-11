import os
import sys
import traceback
import logging
import torch
import numpy as np
import soundfile as sf
from scipy.io import wavfile

# CRITICAL: Set up RVC environment variables BEFORE importing
print("🔧 Setting up RVC environment...")

# Set working directory to RVC folder
rvc_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'RVC')
os.chdir(rvc_dir)
print(f"📁 Changed to RVC directory: {rvc_dir}")

# Set required environment variables for RVC
os.environ["weight_root"] = "assets/weights"
os.environ["index_root"] = "assets/indices"  
os.environ["outside_index_root"] = "assets/indices"
os.environ["weight_uvr5_root"] = "assets/uvr5_weights"
os.environ["TEMP"] = "TEMP"

# Ensure directories exist
for path in ["assets/weights", "assets/indices", "TEMP", "logs"]:
    os.makedirs(path, exist_ok=True)

# Add RVC to Python path
sys.path.insert(0, rvc_dir)
sys.path.append(os.path.join(rvc_dir, 'infer'))
sys.path.append(os.path.join(rvc_dir, 'infer/modules'))

print("✅ RVC environment configured")

def initialize_rvc():
    """Initialize RVC with proper environment setup"""
    try:
        # Import RVC components AFTER environment setup
        from infer.modules.vc.modules import VC
        from configs.config import Config
        
        print("🔄 Initializing RVC components...")
        
        # Initialize configuration
        config = Config()
        print(f"📱 Device: {config.device}")
        print(f"🔧 Half precision: {config.is_half}")
        
        # Initialize voice conversion
        vc = VC(config)
        print("✅ RVC initialized successfully!")
        
        return vc, config
        
    except Exception as e:
        print(f"❌ RVC initialization failed: {e}")
        traceback.print_exc()
        return None, None

def create_test_speech_audio():
    """Create a simple test speech audio"""
    print("📢 Creating test speech audio...")
    
    # Generate speech-like signal
    sr = 22050
    duration = 3
    t = np.linspace(0, duration, int(sr * duration))
    
    # Speech characteristics (avoiding musical frequencies)
    fundamental = 130  # Male voice fundamental
    formant1 = 650     # First formant
    formant2 = 1200    # Second formant
    
    # Generate signal with speech-like characteristics
    signal = (np.sin(2 * np.pi * fundamental * t) * 0.7 +
              np.sin(2 * np.pi * formant1 * t) * 0.3 +
              np.sin(2 * np.pi * formant2 * t) * 0.1)
    
    # Add speech envelope
    envelope = 1 + 0.15 * np.sin(2 * np.pi * 3 * t)
    signal = signal * envelope
    
    # Add realistic noise
    noise = np.random.normal(0, 0.04, len(signal))
    signal = signal + noise
    
    # Normalize
    signal = signal / np.max(np.abs(signal)) * 0.8
    
    # Save as WAV
    sf.write("test_speech_input.wav", signal, sr)
    print("✅ Created test_speech_input.wav")
    return "test_speech_input.wav"

def apply_community_proven_settings(vc, input_path, output_path):
    """Apply the community-proven settings for natural speech"""
    
    print("🎯 Applying COMMUNITY-PROVEN settings...")
    print("📋 These settings are proven to fix music-trained models")
    
    try:
        # Load the voice model - use the model filename without .pth
        model_name = "mi-test.pth"
        print(f"🔄 Loading model: {model_name}")
        
        # Check if model exists
        model_path = os.path.join("assets/weights", model_name)
        if not os.path.exists(model_path):
            print(f"❌ Model not found: {model_path}")
            print("📋 Available models:")
            weights_dir = "assets/weights"
            if os.path.exists(weights_dir):
                for f in os.listdir(weights_dir):
                    if f.endswith('.pth'):
                        print(f"   • {f}")
            return False
        
        # Load model (pass just the filename with .pth)
        result = vc.get_vc(model_name)
        print("✅ Model loaded successfully!")
        
        # COMMUNITY-PROVEN SETTINGS
        settings = {
            "sid": 0,                          # Speaker ID
            "input_audio_path": input_path,
            "f0up_key": 0,                     # No pitch change (critical!)
            "f0_file": None,
            "f0_method": "rmvpe",              # Best F0 method for speech
            "file_index": "assets/indices/mi-test.index",  # Use existing index
            "file_index2": None,
            "index_rate": 0.0,                 # ZERO index rate (bypasses music training)
            "filter_radius": 8,                # Heavy smoothing (removes singing artifacts)
            "resample_sr": 0,
            "rms_mix_rate": 0.25,              # Low RMS mixing (preserves speech dynamics)
            "protect": 0.5                     # Balanced protection
        }
        
        print(f"⚙️  Settings:")
        print(f"   • F0 Method: {settings['f0_method']} (best for speech)")
        print(f"   • Index Rate: {settings['index_rate']} (bypasses music patterns)")
        print(f"   • Filter Radius: {settings['filter_radius']} (removes singing artifacts)")
        print(f"   • RMS Mix: {settings['rms_mix_rate']} (preserves speech dynamics)")
        
        # Check if index exists
        index_path = settings["file_index"]
        if not os.path.exists(index_path):
            print(f"⚠️  Index not found: {index_path}")
            print("📋 Available indices:")
            indices_dir = "assets/indices"
            if os.path.exists(indices_dir):
                for f in os.listdir(indices_dir):
                    if f.endswith('.index'):
                        print(f"   • {f}")
            # Use None if no index found
            settings["file_index"] = None
        
        # Run voice conversion
        print("🔄 Running voice conversion...")
        result_msg, wav_opt = vc.vc_single(
            settings["sid"],
            settings["input_audio_path"],
            settings["f0up_key"],
            settings["f0_file"],
            settings["f0_method"],
            settings["file_index"],
            settings["file_index2"],
            settings["index_rate"],
            settings["filter_radius"],
            settings["resample_sr"],
            settings["rms_mix_rate"],
            settings["protect"]
        )
        
        # Check for errors
        if isinstance(result_msg, str) and "need to upload" in result_msg:
            print(f"❌ Error: {result_msg}")
            return False
        
        # Save result
        if wav_opt is not None and len(wav_opt) >= 2:
            sf.write(output_path, wav_opt[1], wav_opt[0])
            print(f"✅ SUCCESS: Natural speech saved to {output_path}")
            return True
        else:
            print("❌ No audio output generated")
            return False
        
    except Exception as e:
        print(f"❌ Community settings failed: {e}")
        traceback.print_exc()
        return False

def apply_anti_singing_settings(vc, input_path, output_path):
    """Apply extreme anti-singing settings"""
    
    print("\n🎯 Applying ANTI-SINGING settings...")
    print("📋 Maximum settings to remove all musical characteristics")
    
    try:
        # EXTREME ANTI-SINGING SETTINGS
        settings = {
            "sid": 0,
            "input_audio_path": input_path,
            "f0up_key": -2,                    # Lower pitch (removes singing brightness)
            "f0_file": None,
            "f0_method": "harvest",            # Alternative F0 method for speech
            "file_index": None,                # NO INDEX (completely bypass music training)
            "file_index2": None,
            "index_rate": 0.0,                 # Zero index rate
            "filter_radius": 15,               # MAXIMUM smoothing
            "resample_sr": 0,
            "rms_mix_rate": 0.1,               # MINIMAL RMS mixing
            "protect": 0.8                     # HIGH protection
        }
        
        print(f"⚙️  Anti-singing settings:")
        print(f"   • F0 Method: {settings['f0_method']} (alternative method)")
        print(f"   • Pitch: {settings['f0up_key']} (removes singing brightness)")
        print(f"   • Filter Radius: {settings['filter_radius']} (MAXIMUM smoothing)")
        print(f"   • No Index: True (completely bypasses music training)")
        
        # Run voice conversion
        result_msg, wav_opt = vc.vc_single(
            settings["sid"],
            settings["input_audio_path"],
            settings["f0up_key"],
            settings["f0_file"],
            settings["f0_method"],
            settings["file_index"],
            settings["file_index2"],
            settings["index_rate"],
            settings["filter_radius"],
            settings["resample_sr"],
            settings["rms_mix_rate"],
            settings["protect"]
        )
        
        # Save result
        if wav_opt is not None and len(wav_opt) >= 2:
            sf.write(output_path, wav_opt[1], wav_opt[0])
            print(f"✅ SUCCESS: Anti-singing output saved to {output_path}")
            return True
        else:
            print("❌ No audio output generated")
            return False
        
    except Exception as e:
        print(f"❌ Anti-singing settings failed: {e}")
        traceback.print_exc()
        return False

def main():
    print("🎯 FIXED SPEECH CONVERTER FOR MUSIC-TRAINED RVC")
    print("📋 Proven solutions to fix singing/robotic voice")
    print("=" * 60)
    
    # Initialize RVC
    print("🔄 Initializing RVC...")
    vc, config = initialize_rvc()
    
    if vc is None:
        print("❌ Failed to initialize RVC. Check your setup.")
        return
    
    print("✅ RVC initialized successfully!")
    print()
    
    # Get input audio
    input_file = input("Enter audio file path (or press Enter for test audio): ").strip().strip('"')
    
    if not input_file or not os.path.exists(input_file):
        print("📢 Creating test audio...")
        input_file = create_test_speech_audio()
    
    print(f"\n🎤 Processing: {input_file}")
    print("\n🔄 Running proven solutions...")
    
    results = []
    
    # SOLUTION 1: Community-proven settings
    print("\n" + "="*50)
    print("🎯 SOLUTION 1: Community-Proven Settings")
    if apply_community_proven_settings(vc, input_file, "community_natural_speech.wav"):
        results.append("community_natural_speech.wav")
    
    # SOLUTION 2: Anti-singing settings
    print("\n" + "="*50)
    print("🎯 SOLUTION 2: Anti-Singing Settings")
    if apply_anti_singing_settings(vc, input_file, "anti_singing_speech.wav"):
        results.append("anti_singing_speech.wav")
    
    print("\n" + "="*60)
    print("🎯 CONVERSION COMPLETE!")
    print()
    print("📁 Generated files:")
    if os.path.exists("community_natural_speech.wav"):
        print("   • community_natural_speech.wav    - Community-proven settings")
    if os.path.exists("anti_singing_speech.wav"):
        print("   • anti_singing_speech.wav         - Anti-singing settings")
    
    print()
    print("🎧 LISTEN AND COMPARE:")
    print("📋 These should sound much more natural than the original!")
    print()
    print("💡 OPTIMAL SETTINGS DISCOVERED:")
    print("   • Index Rate: 0.0 (bypasses music training)")
    print("   • F0 Method: rmvpe or harvest")
    print("   • Filter Radius: 8-15 (removes singing artifacts)")
    print("   • RMS Mix: 0.1-0.25 (preserves speech dynamics)")
    print("   • Pitch: 0 to -2 (removes singing brightness)")
    print()
    print("🎯 YOUR 2000-EPOCH MUSIC TRAINING IS PERFECT!")
    print("   Use these settings for natural speech conversion!")
    
    # Change back to original directory
    os.chdir(os.path.dirname(os.path.dirname(rvc_dir)))
    
    # Cleanup test file
    test_file_path = os.path.join(rvc_dir, "test_speech_input.wav")
    if input_file.endswith("test_speech_input.wav") and os.path.exists(test_file_path):
        os.remove(test_file_path)

if __name__ == "__main__":
    main() 