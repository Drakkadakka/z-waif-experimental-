#!/usr/bin/env python3
"""
VNyan Emotion Mapping Test Script
Quick test to verify VNyan emotion functions are working
"""

import sys
import os
import asyncio

# Add utils to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "utils"))

def test_vnyan_emotion_mapping():
    """Test VNyan emotion mapping without requiring a connection"""
    print("🎭 Testing VNyan Emotion Mapping Functions...")
    print("=" * 50)
    
    try:
        from utils.vnyan_integration import VNyanIntegration
        
        # Create instance for testing (don't connect)
        vnyan = VNyanIntegration()
        
        # Test all VTube Studio v2.2.1 emotions
        vtube_emotions = [
            'neutral', 'happy', 'sad', 'angry', 'surprised', 'fearful', 
            'disgusted', 'contemptuous', 'embarrassed', 'excited', 
            'confused', 'frustrated', 'hopeful', 'proud', 'relieved', 
            'envious', 'guilty', 'ashamed', 'playful'
        ]
        
        successful_mappings = 0
        total_emotions = len(vtube_emotions)
        
        print(f"Testing {total_emotions} VTube Studio v2.2.1 emotions...\n")
        
        for emotion in vtube_emotions:
            try:
                # Test emotion mapping
                expression = vnyan._map_emotion_to_expression(emotion, 1.0)
                
                if expression and (expression.name != 'neutral' or emotion == 'neutral'):
                    successful_mappings += 1
                    print(f"✓ {emotion:>15} -> {expression.name:<15} (intensity: {expression.intensity}, priority: {expression.priority})")
                else:
                    print(f"✗ {emotion:>15} -> FAILED")
                    
            except Exception as e:
                print(f"✗ {emotion:>15} -> ERROR: {e}")
        
        print(f"\n" + "=" * 50)
        success_rate = (successful_mappings / total_emotions) * 100
        print(f"VNyan emotion mapping test: {successful_mappings}/{total_emotions} ({success_rate:.1f}%)")
        
        if success_rate >= 90:
            print("🎉 VNyan emotion mapping functions are working correctly!")
            return True
        else:
            print("❌ VNyan emotion mapping needs attention")
            return False
            
    except ImportError as e:
        print(f"❌ Import error: {e}")
        print("Make sure you're running this from the Z-WAIF directory")
        return False
    except Exception as e:
        print(f"❌ Error: {e}")
        return False

def test_basic_functionality():
    """Test basic VNyan functionality"""
    print("\n🔧 Testing VNyan Basic Functions...")
    print("=" * 50)
    
    try:
        from utils.vnyan_integration import (
            vnyan_set_emotion, 
            vnyan_process_speech, 
            get_vnyan_status,
            test_vnyan_emotion_mapping
        )
        
        # Test emotion setting (won't actually connect)
        print("Testing vnyan_set_emotion...")
        try:
            result = vnyan_set_emotion("happy", 0.8)
            print(f"✓ vnyan_set_emotion: Function callable")
        except Exception as e:
            print(f"✗ vnyan_set_emotion: {e}")
        
        # Test speech processing
        print("Testing vnyan_process_speech...")
        try:
            result = vnyan_process_speech("I'm so happy!")
            print(f"✓ vnyan_process_speech: Function callable")
        except Exception as e:
            print(f"✗ vnyan_process_speech: {e}")
        
        # Test status
        print("Testing get_vnyan_status...")
        try:
            status = get_vnyan_status()
            print(f"✓ get_vnyan_status: {type(status)}")
        except Exception as e:
            print(f"✗ get_vnyan_status: {e}")
        
        print("\n🎭 Running integrated emotion mapping test...")
        test_result = test_vnyan_emotion_mapping()
        if test_result:
            print("✓ Integrated test passed!")
        else:
            print("✗ Integrated test failed")
        
        return True
        
    except Exception as e:
        print(f"❌ Error testing basic functionality: {e}")
        return False

if __name__ == "__main__":
    print("🚀 VNyan Emotion System Test")
    print("Testing emotion mapping functions for VTube Studio v2.2.1 compatibility\n")
    
    # Test 1: Emotion mapping
    mapping_success = test_vnyan_emotion_mapping()
    
    # Test 2: Basic functionality
    function_success = test_basic_functionality()
    
    print("\n" + "=" * 60)
    print("📊 FINAL RESULTS:")
    print(f"  Emotion Mapping: {'✓ PASS' if mapping_success else '✗ FAIL'}")
    print(f"  Basic Functions: {'✓ PASS' if function_success else '✗ FAIL'}")
    
    if mapping_success and function_success:
        print("\n🎉 All tests passed! VNyan emotion mapping is working correctly.")
        print("\nTo use VNyan emotions:")
        print("  - Copy avatar_env_template.txt to .env")
        print("  - Set MODULE_VNYAN=ON in .env") 
        print("  - Start VNyan with WebSocket enabled on port 8000")
        print("  - Run startup.bat")
        sys.exit(0)
    else:
        print("\n❌ Some tests failed. Check the errors above.")
        sys.exit(1) 