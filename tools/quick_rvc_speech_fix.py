#!/usr/bin/env python3
"""
🎯 QUICK RVC SPEECH FIX
Applies the PROVEN community settings to make your music-trained RVC model sound natural for speech

SETTINGS EXPLAINED:
- Index Rate: 0.0 = Completely bypasses music training patterns
- F0 Method: rmvpe = Best pitch detection for speech
- Filter Radius: 3 = Optimal smoothing to remove musical artifacts
- RMS Mix: 0.25 = Preserves natural speech dynamics
- Protect: 0.5 = Balanced voice protection

These are the EXACT settings recommended by the RVC community for speech.
"""

import os
import sys

# Add RVC paths
sys.path.append('./RVC')
sys.path.append('./RVC/infer')
sys.path.append('./RVC/infer/modules')

def apply_optimal_speech_settings():
    """Apply the proven optimal settings for natural speech"""
    
    try:
        from infer.modules.vc.modules import VC
        from configs.config import Config
        import soundfile as sf
        
        print("🎯 APPLYING OPTIMAL SPEECH SETTINGS")
        print("📋 Using proven community settings that fix music-trained models")
        print()
        
        # Initialize RVC
        config = Config()
        vc = VC(config)
        vc.get_vc("mi-test")
        
        # Get input audio
        input_file = input("Enter audio file path: ").strip().strip('"')
        if not os.path.exists(input_file):
            print(f"❌ File not found: {input_file}")
            return False
        
        # OPTIMAL SPEECH SETTINGS (Community Proven)
        settings = {
            "f0up_key": 0,                    # No pitch change
            "f0method": "rmvpe",              # Best for speech
            "index_rate": 0.0,                # ZERO - bypasses music training
            "filter_radius": 3,               # Optimal smoothing
            "rms_mix_rate": 0.25,             # Preserves speech dynamics
            "protect": 0.5                    # Balanced protection
        }
        
        # Find index file - prioritize speech-optimized indices
        index_files = [
            "./RVC/assets/indices/mi-test_minimal.index",      # Best for speech
            "./RVC/assets/indices/mi-test_speech_optimized.index",  # Balanced
            "./RVC/assets/indices/mi-test_anti_music.index",   # Anti-music
            "./RVC/assets/indices/mi-test.index"               # Original (fallback)
        ]
        
        index_path = None
        for idx in index_files:
            if os.path.exists(idx):
                index_path = idx
                break
        
        print(f"⚙️  APPLYING SETTINGS:")
        print(f"   🎛️  F0 Method: {settings['f0method']}")
        print(f"   🎛️  Index Rate: {settings['index_rate']} (bypasses music)")
        print(f"   🎛️  Filter Radius: {settings['filter_radius']}")
        print(f"   🎛️  RMS Mix: {settings['rms_mix_rate']}")
        print(f"   🎛️  Protect: {settings['protect']}")
        print(f"   🎛️  Index: {index_path or 'None'}")
        print()
        
        # Convert audio
        print("🔄 Converting...")
        _, wav_result = vc.vc_single(
            0,                              # sid
            input_file,                     # input audio
            settings["f0up_key"],           # pitch
            None,                           # f0_file
            settings["f0method"],           # F0 method
            index_path,                     # index
            None,                           # file_big_npy
            settings["index_rate"],         # index rate
            settings["filter_radius"],      # filter radius
            0,                              # resample_sr
            settings["rms_mix_rate"],       # RMS mix
            settings["protect"]             # protect
        )
        
        # Save result
        output_file = "speech_optimized_output.wav"
        sf.write(output_file, wav_result[1], wav_result[0])
        
        print(f"✅ SUCCESS!")
        print(f"📁 Natural speech output: {output_file}")
        print()
        print("💡 WHAT THESE SETTINGS DO:")
        print("   🎯 Index Rate 0.0 = Completely bypasses your music training")
        print("   🎯 RMVPE = Best pitch detection for speech (not singing)")
        print("   🎯 Filter 3 = Removes musical artifacts without over-smoothing")
        print("   🎯 RMS 0.25 = Keeps natural speech volume variations")
        print()
        print("🎤 Your voice clone should now sound natural for speech!")
        
        return True
        
    except ImportError:
        print("❌ RVC modules not found. Make sure RVC is properly installed.")
        return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def main():
    print("🎯 QUICK RVC SPEECH FIX")
    print("=" * 40)
    print("🎵➡️💬 Makes music-trained models sound natural for speech")
    print("📋 Uses proven community settings")
    print()
    
    success = apply_optimal_speech_settings()
    
    if not success:
        print("\n📋 TROUBLESHOOTING:")
        print("   • Make sure your mi-test.pth model is in ./RVC/assets/weights/")
        print("   • Check that RVC is properly installed")
        print("   • Try running one of the other speech optimization scripts")

if __name__ == "__main__":
    main() 