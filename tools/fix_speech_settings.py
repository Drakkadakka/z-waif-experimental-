import os
import sys

from scipy.io import wavfile

# Ensure RVC package is resolvable regardless of CWD
HERE = os.path.dirname(os.path.abspath(__file__))
RVC_ROOT = os.path.abspath(os.path.join(HERE, '..', 'RVC'))
if RVC_ROOT not in sys.path:
    sys.path.insert(0, RVC_ROOT)

try:
    from configs.config import Config  # type: ignore[import-not-found]
except Exception:
    # Fallback if RVC is installed as a package
    from RVC.configs.config import Config  # type: ignore[import-not-found]

from infer.modules.vc.modules import VC  # type: ignore[import-not-found]

def test_speech_settings(input_audio_path, output_dir="speech_tests"):
    """Test different RVC settings to make speech sound more natural like the reference model"""
    
    # Create output directory
    os.makedirs(output_dir, exist_ok=True)
    
    # Initialize RVC
    config = Config()
    vc = VC(config)
    vc.get_vc("mi-test")  # Your model name
    
    # Index path - USE THE SPEECH-OPTIMIZED INDEX (not the music-based one)
    index_path = "./RVC/assets/indices/mi-test_minimal.index"
    
    # Test configurations based on the reference gothmommy model settings
    test_configs = [
        {
            "name": "gothmommy_style_exact",
            "f0up_key": 0,           # No pitch change
            "f0method": "rmvpe",     # Better for speech
            "index_rate": 0.0,       # EXACTLY like reference model (defaultIndexRatio: 0)
            "filter_radius": 3,      # Standard smoothing
            "rms_mix_rate": 0.5,     # Balanced mixing
            "protect": 0.5          # Same as reference (defaultProtect: 0.5)
        },
        {
            "name": "gothmommy_style_minimal_index", 
            "f0up_key": 0,
            "f0method": "rmvpe",
            "index_rate": 0.05,      # Very minimal index (close to reference)
            "filter_radius": 3,      
            "rms_mix_rate": 0.5,     
            "protect": 0.5          
        },
        {
            "name": "natural_speech_optimized",
            "f0up_key": 0,
            "f0method": "rmvpe",
            "index_rate": 0.1,       # Low index for natural sound
            "filter_radius": 5,      # Slight smoothing
            "rms_mix_rate": 0.4,     # Less volume mixing
            "protect": 0.6          # Slightly more protection
        },
        {
            "name": "clean_speech_focus",
            "f0up_key": 0,           
            "f0method": "harvest",   # Alternative method for clarity
            "index_rate": 0.0,       # No index influence
            "filter_radius": 7,      # More smoothing for clarity
            "rms_mix_rate": 0.3,     # Minimal volume mixing
            "protect": 0.7          # Higher protection for cleaner sound
        },
        {
            "name": "anti_robotic_max",
            "f0up_key": -1,          # Slightly lower pitch
            "f0method": "rmvpe",
            "index_rate": 0.0,       # Zero index to remove robotic artifacts
            "filter_radius": 10,     # Maximum smoothing
            "rms_mix_rate": 0.2,     # Very low mixing
            "protect": 0.8          # High protection
        }
    ]
    
    print(f"🎤 Testing {len(test_configs)} configurations for natural speech...")
    print(f"📋 Using settings inspired by gothmommy model (defaultIndexRatio: 0)")
    print(f"📁 Input: {input_audio_path}")
    print(f"📁 Output directory: {output_dir}")
    print()
    
    for i, config_test in enumerate(test_configs, 1):
        try:
            print(f"⚙️  Testing {i}/{len(test_configs)}: {config_test['name']}")
            
            output_path = os.path.join(output_dir, f"{config_test['name']}_output.wav")
            
            # Run voice conversion
            _, wav_opt = vc.vc_single(
                0,  # sid
                input_audio_path,
                config_test["f0up_key"],
                None,  # f0_file
                config_test["f0method"],
                index_path,
                None,  # file_big_npy
                config_test["index_rate"],
                config_test["filter_radius"],
                0,  # resample_sr
                config_test["rms_mix_rate"],
                config_test["protect"]
            )
            
            # Save result
            wavfile.write(output_path, wav_opt[0], wav_opt[1])
            print(f"   ✅ Saved: {output_path}")
            
            # Print settings used
            print(f"   📋 Settings: index_rate={config_test['index_rate']}, "
                  f"protect={config_test['protect']}, "
                  f"f0method={config_test['f0method']}, "
                  f"filter_radius={config_test['filter_radius']}")
            print()
            
        except Exception as e:
            print(f"   ❌ Failed: {e}")
            print()
    
    print("🎯 Conversion complete!")
    print()
    print("🔍 How to evaluate results:")
    print("• 'gothmommy_style_exact' should sound most natural (uses index_rate=0.0)")
    print("• 'anti_robotic_max' should remove all robotic artifacts")
    print("• 'clean_speech_focus' should sound clearest for speech")
    print()
    print("🎯 RECOMMENDED SETTINGS for natural speech:")
    print("• Index Rate: 0.0 to 0.1 (like the reference model)")
    print("• Protect: 0.5 to 0.7")
    print("• F0 Method: rmvpe")
    print("• Filter Radius: 3 to 7")
    print()
    print("📝 Next steps:")
    print("1. Listen to all outputs and pick the most natural one")
    print("2. Use those exact settings for all future conversions")
    print("3. The 'gothmommy_style_exact' should sound most like your reference!")

def apply_optimal_settings(input_audio_path, output_path="natural_speech_final.wav"):
    """Apply the optimal settings directly based on reference model"""
    
    print("🎯 Applying optimal settings based on gothmommy reference model...")
    
    # Initialize RVC
    config = Config()
    vc = VC(config)
    vc.get_vc("mi-test")
    
    # Index path - USE THE SPEECH-OPTIMIZED INDEX (not the music-based one)
    index_path = "./RVC/assets/indices/mi-test_minimal.index"
    
    # Optimal settings based on reference model
    optimal_config = {
        "f0up_key": 0,           # No pitch change
        "f0method": "rmvpe",     # Best for speech
        "index_rate": 0.0,       # ZERO index like reference (defaultIndexRatio: 0)
        "filter_radius": 3,      # Standard smoothing
        "rms_mix_rate": 0.5,     # Balanced
        "protect": 0.5          # Same as reference (defaultProtect: 0.5)
    }
    
    try:
        print(f"📁 Processing: {input_audio_path}")
        
        # Run voice conversion with optimal settings
        _, wav_opt = vc.vc_single(
            0,  # sid
            input_audio_path,
            optimal_config["f0up_key"],
            None,  # f0_file
            optimal_config["f0method"],
            index_path,
            None,  # file_big_npy
            optimal_config["index_rate"],
            optimal_config["filter_radius"],
            0,  # resample_sr
            optimal_config["rms_mix_rate"],
            optimal_config["protect"]
        )
        
        # Save result
        wavfile.write(output_path, wav_opt[0], wav_opt[1])
        print(f"✅ Saved natural speech to: {output_path}")
        print()
        print("🎤 Settings used (matching gothmommy reference):")
        for key, value in optimal_config.items():
            print(f"   • {key}: {value}")
        
        return True
        
    except Exception as e:
        print(f"❌ Failed: {e}")
        return False

if __name__ == "__main__":
    print("🎯 RVC Natural Speech Optimizer")
    print("📋 Based on gothmommy model settings (defaultIndexRatio: 0)")
    print()
    
    # You'll need to provide a speech audio file to test with
    input_file = input("Enter path to your input audio file (speech to convert): ").strip().strip('"')
    
    if not os.path.exists(input_file):
        print(f"❌ File not found: {input_file}")
        print("Please provide a valid audio file path")
        exit(1)
    
    print()
    choice = input("Choose option:\n1. Test multiple settings\n2. Apply optimal settings directly\nEnter 1 or 2: ").strip()
    
    if choice == "1":
        test_speech_settings(input_file)
    elif choice == "2":
        apply_optimal_settings(input_file)
    else:
        print("Invalid choice. Running tests by default...")
        test_speech_settings(input_file) 