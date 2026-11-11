import os
import sys
import numpy as np
from scipy.io import wavfile
import librosa

# Add RVC path
sys.path.append('./RVC')

def create_test_speech():
    """Create a simple speech-like test audio"""
    print("Creating test speech audio...")
    
    # Generate a simple monotone speech pattern
    sample_rate = 22050
    duration = 3
    t = np.linspace(0, duration, int(sample_rate * duration))
    
    # Create speech-like formants (avoiding musical frequencies)
    fundamental = 120  # Low male voice fundamental
    formant1 = 600     # First formant
    formant2 = 1100    # Second formant
    
    # Generate the base signal
    signal = (np.sin(2 * np.pi * fundamental * t) * 0.6 +
              np.sin(2 * np.pi * formant1 * t) * 0.3 +
              np.sin(2 * np.pi * formant2 * t) * 0.1)
    
    # Add speech-like amplitude modulation (not musical rhythm)
    modulation = 1 + 0.1 * np.sin(2 * np.pi * 3 * t)  # Slow speech rhythm
    signal = signal * modulation
    
    # Add noise to make it more speech-like
    noise = np.random.normal(0, 0.05, len(signal))
    signal = signal + noise
    
    # Normalize
    signal = signal / np.max(np.abs(signal)) * 0.8
    signal = (signal * 32767).astype(np.int16)
    
    wavfile.write("test_speech.wav", sample_rate, signal)
    print("✅ Created test_speech.wav")
    return "test_speech.wav"

def force_natural_speech_conversion(input_path, output_path="natural_forced.wav"):
    """Force natural speech by completely avoiding music-like settings"""
    
    try:
        from configs.config import Config
        from infer.modules.vc.modules import VC
    except ImportError:
        print("❌ RVC modules not available")
        return False
    
    print("🎯 Forcing natural speech conversion...")
    print("📋 Using EXTREME anti-music settings")
    
    try:
        # Initialize RVC
        config = Config()
        vc = VC(config)
        vc.get_vc("mi-test")
        
        # EXTREME ANTI-MUSIC SETTINGS
        anti_music_settings = [
            {
                "name": "ZERO_INDEX_FLAT_PITCH",
                "f0up_key": 0,           # No pitch modification
                "f0method": "rmvpe",     # Most stable for speech
                "index_rate": 0.0,       # ZERO index influence
                "filter_radius": 15,     # MAXIMUM smoothing to remove music artifacts
                "rms_mix_rate": 0.0,     # No RMS mixing (keeps original dynamics)
                "protect": 1.0,          # MAXIMUM protection
                "index_path": None       # Don't use any index at all
            },
            {
                "name": "NO_INDEX_SPEECH_FOCUS",
                "f0up_key": -2,          # Slightly lower pitch (less musical)
                "f0method": "harvest",   # Alternative F0 method
                "index_rate": 0.0,       
                "filter_radius": 20,     # Even more smoothing
                "rms_mix_rate": 0.1,     # Minimal mixing
                "protect": 0.9,          
                "index_path": None
            },
            {
                "name": "MINIMAL_INDEX_HEAVY_SMOOTH",
                "f0up_key": 0,
                "f0method": "rmvpe",
                "index_rate": 0.0,       # Still zero index
                "filter_radius": 25,     # Extreme smoothing
                "rms_mix_rate": 0.2,     
                "protect": 0.8,
                "index_path": "./RVC/assets/indices/mi-test_minimal.index"
            }
        ]
        
        results = []
        
        for i, settings in enumerate(anti_music_settings, 1):
            try:
                print(f"\n🔄 Test {i}/3: {settings['name']}")
                output_file = f"{settings['name']}_{output_path}"
                
                # Run conversion with anti-music settings
                _, wav_opt = vc.vc_single(
                    0,  # sid
                    input_path,
                    settings["f0up_key"],
                    None,  # f0_file
                    settings["f0method"],
                    settings["index_path"],  # May be None
                    None,  # file_big_npy
                    settings["index_rate"],
                    settings["filter_radius"],
                    0,  # resample_sr
                    settings["rms_mix_rate"],
                    settings["protect"]
                )
                
                # Save result
                wavfile.write(output_file, wav_opt[0], wav_opt[1])
                print(f"   ✅ Saved: {output_file}")
                print(f"   📋 Settings: index_rate={settings['index_rate']}, filter={settings['filter_radius']}, protect={settings['protect']}")
                
                results.append(output_file)
                
            except Exception as e:
                print(f"   ❌ Failed: {e}")
        
        return results
        
    except Exception as e:
        print(f"❌ RVC initialization failed: {e}")
        return False

def post_process_audio(input_path, output_path):
    """Post-process audio to remove any remaining musical characteristics"""
    
    try:
        # Load audio
        y, sr = librosa.load(input_path, sr=22050)
        
        print(f"📢 Post-processing {input_path} to remove musical artifacts...")
        
        # Apply heavy low-pass filtering to remove musical brightness
        y_filtered = librosa.effects.preemphasis(y, coef=-0.97)  # Remove high-frequency musical artifacts
        
        # Reduce dynamic range (music has high dynamic range, speech doesn't)
        y_compressed = librosa.util.normalize(y_filtered)
        
        # Apply spectral gating to reduce musical harmonics
        stft = librosa.stft(y_compressed)
        magnitude = np.abs(stft)
        phase = np.angle(stft)
        
        # Reduce harmonic content (musical artifacts)
        magnitude_smoothed = np.zeros_like(magnitude)
        for i in range(magnitude.shape[0]):
            # Apply heavy smoothing to each frequency bin
            magnitude_smoothed[i] = np.convolve(magnitude[i], np.ones(5)/5, mode='same')
        
        # Reconstruct audio
        stft_processed = magnitude_smoothed * np.exp(1j * phase)
        y_final = librosa.istft(stft_processed)
        
        # Normalize and save
        y_final = librosa.util.normalize(y_final)
        wavfile.write(output_path, sr, (y_final * 32767).astype(np.int16))
        
        print(f"   ✅ Post-processed: {output_path}")
        return True
        
    except Exception as e:
        print(f"   ❌ Post-processing failed: {e}")
        return False

def main():
    print("🎯 FORCE NATURAL SPEECH - Anti-Music Voice Conversion")
    print("📋 This uses extreme settings to override musical training")
    print()
    
    # Check if user has input audio
    input_file = input("Enter audio file path (or press Enter to use generated test): ").strip().strip('"')
    
    if not input_file or not os.path.exists(input_file):
        print("📢 Creating test audio...")
        input_file = create_test_speech()
    
    print()
    print("🔧 Running EXTREME anti-music conversions...")
    
    # Run forced natural speech conversion
    results = force_natural_speech_conversion(input_file)
    
    if results:
        print()
        print("🎯 CONVERSION COMPLETE!")
        print()
        print("📁 Generated files:")
        for result in results:
            print(f"   • {result}")
        
        print()
        print("📢 Now applying post-processing to remove remaining musical artifacts...")
        
        # Post-process each result
        processed_results = []
        for result in results:
            processed_name = f"PROCESSED_{result}"
            if post_process_audio(result, processed_name):
                processed_results.append(processed_name)
        
        print()
        print("🎯 FINAL RESULTS:")
        print("📁 Listen to these post-processed files:")
        for processed in processed_results:
            print(f"   • {processed}")
        
        print()
        print("💡 WHAT TO EXPECT:")
        print("• ZERO_INDEX files should have NO musical artifacts")
        print("• NO_INDEX files bypass the music training completely") 
        print("• PROCESSED files have additional musical artifact removal")
        print()
        print("🎯 If these STILL sound musical, the issue is in the base model weights")
        print("   In that case, you'd need to retrain with speech-only data")
        
    else:
        print("❌ Conversion failed. Check your RVC setup.")
    
    # Cleanup
    if input_file == "test_speech.wav" and os.path.exists(input_file):
        os.remove(input_file)

if __name__ == "__main__":
    main() 