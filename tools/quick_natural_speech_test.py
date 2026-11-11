import os
import sys
sys.path.append('./RVC')

from scipy.io import wavfile
from configs.config import Config
from infer.modules.vc.modules import VC

def test_singing_vs_natural(input_audio_path):
    """Compare the singing index vs natural speech indices"""
    
    if not os.path.exists(input_audio_path):
        print(f"❌ Audio file not found: {input_audio_path}")
        return
    
    print("🎯 Testing: Singing vs Natural Speech Indices")
    print(f"📁 Input: {input_audio_path}")
    print()
    
    # Initialize RVC
    config = Config()
    vc = VC(config)
    vc.get_vc("mi-test")
    
    # Test configurations
    tests = [
        {
            "name": "OLD_SINGING_STYLE",
            "index": "./RVC/assets/indices/mi-test.index",  # Original music-based
            "index_rate": 0.3,
            "description": "Uses music-trained index - will sound like singing"
        },
        {
            "name": "NEW_MINIMAL_NATURAL", 
            "index": "./RVC/assets/indices/mi-test_minimal.index",  # New speech-optimized
            "index_rate": 0.0,
            "description": "Uses speech-optimized minimal index - natural conversation"
        },
        {
            "name": "NEW_SPEECH_OPTIMIZED",
            "index": "./RVC/assets/indices/mi-test_speech_optimized.index",  # New speech-optimized
            "index_rate": 0.3,
            "description": "Uses speech-optimized index - balanced accuracy & naturalness"
        }
    ]
    
    # Optimal settings for natural speech
    base_settings = {
        "f0up_key": 0,           # No pitch change
        "f0method": "rmvpe",     # Best for speech
        "filter_radius": 3,      # Standard smoothing
        "rms_mix_rate": 0.5,     # Balanced mixing
        "protect": 0.5          # Balanced protection
    }
    
    for i, test in enumerate(tests, 1):
        try:
            print(f"🎤 Test {i}/3: {test['name']}")
            print(f"   📋 {test['description']}")
            
            if not os.path.exists(test['index']):
                print(f"   ❌ Index not found: {test['index']}")
                continue
            
            output_path = f"{test['name']}_output.wav"
            
            # Run voice conversion
            _, wav_opt = vc.vc_single(
                0,  # sid
                input_audio_path,
                base_settings["f0up_key"],
                None,  # f0_file
                base_settings["f0method"],
                test['index'],
                None,  # file_big_npy
                test['index_rate'],
                base_settings["filter_radius"],
                0,  # resample_sr
                base_settings["rms_mix_rate"],
                base_settings["protect"]
            )
            
            # Save result
            wavfile.write(output_path, wav_opt[0], wav_opt[1])
            print(f"   ✅ Saved: {output_path}")
            print(f"   ⚙️  Index rate: {test['index_rate']}")
            print()
            
        except Exception as e:
            print(f"   ❌ Failed: {e}")
            print()
    
    print("🎯 COMPARISON COMPLETE!")
    print()
    print("🔍 Listen to the outputs:")
    print("• OLD_SINGING_STYLE_output.wav - Should sound musical/singing")
    print("• NEW_MINIMAL_NATURAL_output.wav - Should sound like natural conversation")
    print("• NEW_SPEECH_OPTIMIZED_output.wav - Balanced quality & naturalness")
    print()
    print("🎯 The NEW_MINIMAL_NATURAL should fix your singing problem!")
    print()
    print("📋 For future use:")
    print("• Always use: mi-test_minimal.index")  
    print("• Set index_rate: 0.0 to 0.1")
    print("• This completely avoids the musical training data")

if __name__ == "__main__":
    print("🎤 Quick Natural Speech Test")
    print("🎯 Compare singing vs natural speech indices")
    print()
    
    input_file = input("Enter path to your speech audio file: ").strip().strip('"')
    
    if input_file:
        test_singing_vs_natural(input_file)
    else:
        print("❌ No input file provided") 