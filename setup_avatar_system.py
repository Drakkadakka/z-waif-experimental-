#!/usr/bin/env python3
"""
Z-WAIF Avatar System Setup Script
Comprehensive setup and verification script for the complete avatar integration system.
"""

import os
import sys
import subprocess
import json
from pathlib import Path
from typing import List, Dict, Any

def print_header(title: str):
    """Print a formatted header"""
    print("\n" + "=" * 60)
    print(f"🤖 {title}")
    print("=" * 60)

def print_step(step: str, status: str = ""):
    """Print a setup step"""
    if status:
        print(f"  {step}... {status}")
    else:
        print(f"  {step}...")

def check_python_version():
    """Check Python version compatibility"""
    print_step("Checking Python version")
    
    version = sys.version_info
    if version.major < 3 or (version.major == 3 and version.minor < 8):
        print(f"    ❌ Python {version.major}.{version.minor} is not supported")
        print(f"    ✅ Please upgrade to Python 3.8 or higher")
        return False
    
    print(f"    ✅ Python {version.major}.{version.minor}.{version.micro}")
    return True

def install_dependencies():
    """Install required dependencies"""
    print_step("Installing dependencies")
    
    try:
        # Core dependencies
        core_deps = [
            "websockets>=11.0.3",
            "pyvts>=0.3.2",
            "numpy>=1.24.4",
            "python-dotenv>=1.0.0",
            "psutil>=5.9.0"
        ]
        
        # Optional dependencies for enhanced features
        optional_deps = [
            "dash>=2.0.0",
            "plotly>=5.0.0",
            "pandas>=1.5.0",
            "transformers>=4.36.0",
            "torch>=2.0.0",
            "librosa>=0.10.0",
            "textblob>=0.17.0",
            "pydub>=0.25.1",
            "PyYAML>=6.0"
        ]
        
        # Install core dependencies
        print("    Installing core dependencies...")
        subprocess.check_call([sys.executable, "-m", "pip", "install"] + core_deps, 
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        
        # Install optional dependencies (continue on error)
        print("    Installing optional dependencies...")
        for dep in optional_deps:
            try:
                subprocess.check_call([sys.executable, "-m", "pip", "install", dep], 
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            except subprocess.CalledProcessError:
                print(f"      ⚠️ Failed to install {dep} (optional)")
        
        print("    ✅ Dependencies installed")
        return True
        
    except subprocess.CalledProcessError as e:
        print(f"    ❌ Failed to install dependencies: {e}")
        return False

def create_directories():
    """Create necessary directories"""
    print_step("Creating directories")
    
    directories = [
        "logs",
        "test_data",
        "configs",
        "models"
    ]
    
    for dir_name in directories:
        Path(dir_name).mkdir(exist_ok=True)
        print(f"    ✅ {dir_name}/")
    
    return True

def create_default_config():
    """Create default configuration files"""
    print_step("Creating default configuration")
    
    # Avatar system configuration
    avatar_config = {
        "vtube": {
            "enabled": True,
            "host": "localhost",
            "port": 8001,
            "update_fps": 20,
            "emotion_intensity_default": 0.8,
            "background_behaviors_enabled": True
        },
        "vnyan": {
            "enabled": True,
            "host": "localhost", 
            "port": 8000,
            "update_fps": 20,
            "emotion_intensity_default": 0.8,
            "physics_effects_enabled": True
        },
        "unified": {
            "enabled": True,
            "fps": 20,
            "emotion_sync_mode": "PARALLEL",
            "auto_emotion_detection": True
        },
        "logging": {
            "level": "INFO",
            "to_file": True,
            "to_console": True,
            "performance_tracking": True
        }
    }
    
    config_file = Path("configs/avatar_config.yaml")
    if not config_file.exists():
        try:
            import yaml
            with open(config_file, 'w') as f:
                yaml.dump(avatar_config, f, default_flow_style=False, indent=2)
            print("    ✅ avatar_config.yaml created")
        except ImportError:
            # Fallback to JSON if PyYAML not available
            config_file = Path("configs/avatar_config.json")
            with open(config_file, 'w') as f:
                json.dump(avatar_config, f, indent=2)
            print("    ✅ avatar_config.json created")
    else:
        print("    ℹ️ Configuration file already exists")
    
    # Environment template
    env_template = """# Z-WAIF Avatar System Environment Variables
# Copy these to your .env file and adjust as needed

# VTube Studio Configuration
MODULE_VTUBE=ON
USE_ADVANCED_VTUBE=true
VTUBE_STUDIO_API_PORT=8001
VTUBE_UPDATE_FPS=20
EMOTION_INTENSITY_DEFAULT=0.8

# VNyan Configuration
MODULE_VNYAN=ON
USE_VNYAN=true
VNYAN_HOST=localhost
VNYAN_PORT=8000
VNYAN_UPDATE_FPS=20
VNYAN_EMOTION_INTENSITY_DEFAULT=0.8

# Unified Controller Configuration
UNIFIED_CONTROLLER_FPS=20
EMOTION_SYNC_MODE=PARALLEL
AUTO_EMOTION_DETECTION=true

# Dashboard and Testing
AVATAR_ENABLE_DASHBOARD=false
AVATAR_ENABLE_TESTING=false
AVATAR_DEBUG_MODE=false
AVATAR_LOG_TO_FILE=true
AVATAR_LOG_PERFORMANCE=true
"""
    
    env_file = Path("avatar_env_template.txt")
    if not env_file.exists():
        with open(env_file, 'w') as f:
            f.write(env_template)
        print("    ✅ avatar_env_template.txt created")
    
    return True

def verify_installation():
    """Verify the avatar system installation"""
    print_step("Verifying installation")
    
    try:
        # Test imports
        sys.path.insert(0, "utils")
        
        from utils.enhanced_logging import avatar_logger
        print("    ✅ Enhanced logging system")
        
        from utils.avatar_config_manager import get_config
        print("    ✅ Configuration manager")
        
        from utils.emotion_detection_engine import emotion_engine
        print("    ✅ Emotion detection engine")
        
        from utils.unified_avatar_controller import UnifiedAvatarController
        print("    ✅ Unified avatar controller")
        
        try:
            from utils.avatar_dashboard import AvatarDashboard
            print("    ✅ Avatar dashboard")
        except ImportError:
            print("    ⚠️ Avatar dashboard (optional dependencies missing)")
        
        try:
            from utils.avatar_testing_suite import test_framework
            print("    ✅ Testing suite")
        except ImportError:
            print("    ⚠️ Testing suite (optional dependencies missing)")
        
        from utils.avatar_system_manager import AvatarSystemManager
        print("    ✅ Avatar system manager")
        
        return True
        
    except ImportError as e:
        print(f"    ❌ Import error: {e}")
        return False

def run_quick_test():
    """Run a quick system test"""
    print_step("Running quick system test")
    
    try:
        sys.path.insert(0, "utils")
        
        # Test emotion detection
        from utils.emotion_detection_engine import detect_emotion_from_text
        result = detect_emotion_from_text("I am happy!")
        
        if result.emotion.value == "happy":
            print("    ✅ Emotion detection working")
        else:
            print(f"    ⚠️ Emotion detection returned: {result.emotion.value}")
        
        # Test configuration
        from utils.avatar_config_manager import get_config
        config = get_config()
        
        if config:
            print("    ✅ Configuration system working")
        else:
            print("    ❌ Configuration system failed")
            return False
        
        return True
        
    except Exception as e:
        print(f"    ❌ Test failed: {e}")
        return False

def main():
    """Main setup function"""
    print_header("Z-WAIF Avatar System Setup")
    
    print("This script will set up the complete avatar integration system including:")
    print("  • VTube Studio Advanced Controller")
    print("  • VNyan Integration System") 
    print("  • Unified Avatar Controller")
    print("  • Emotion Detection Engine")
    print("  • Real-time Dashboard")
    print("  • Testing Suite")
    print("  • Configuration Management")
    print("  • Enhanced Logging")
    
    # Setup steps
    steps = [
        ("Python Version Check", check_python_version),
        ("Dependencies", install_dependencies),
        ("Directories", create_directories),
        ("Configuration", create_default_config),
        ("Installation Verification", verify_installation),
        ("Quick Test", run_quick_test)
    ]
    
    results = []
    
    for step_name, step_func in steps:
        print_header(step_name)
        success = step_func()
        results.append((step_name, success))
        
        if not success and step_name == "Python Version Check":
            print("\n❌ Setup cannot continue with incompatible Python version")
            sys.exit(1)
    
    # Summary
    print_header("Setup Summary")
    
    all_success = True
    for step_name, success in results:
        status = "✅ Success" if success else "❌ Failed"
        print(f"  {step_name}: {status}")
        if not success:
            all_success = False
    
    if all_success:
        print("\n🎉 Avatar System Setup Complete!")
        print("\nNext steps:")
        print("  1. Copy avatar_env_template.txt to .env and configure")
        print("  2. Start VTube Studio and/or VNyan")
        print("  3. Run python main.py to start Z-WAIF with avatar integration")
        print("  4. Optional: Run python start_avatar_dashboard.py for monitoring")
        
        print("\nUseful commands:")
        print("  python start_avatar_dashboard.py          # Start dashboard")
        print("  python -m utils.avatar_testing_suite      # Run tests")
        print("  python -m utils.avatar_system_manager      # System status")
        
    else:
        print("\n⚠️ Setup completed with errors")
        print("Some features may not be available. Check the error messages above.")
    
    return all_success

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1) 