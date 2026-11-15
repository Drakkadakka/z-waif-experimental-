#!/usr/bin/env python3
"""
Z-WAIF Avatar Dashboard Launcher
Standalone script to launch the avatar system dashboard for monitoring and control.
"""

import os
import sys
import asyncio
import argparse
from pathlib import Path

# Add utils to path
sys.path.insert(0, str(Path(__file__).parent / "utils"))

def main():
    parser = argparse.ArgumentParser(description="Z-WAIF Avatar System Dashboard")
    parser.add_argument("--host", default="localhost", help="Dashboard host (default: localhost)")
    parser.add_argument("--port", type=int, default=8050, help="Dashboard port (default: 8050)")
    parser.add_argument("--no-init", action="store_true", help="Skip avatar system initialization")
    parser.add_argument("--debug", action="store_true", help="Enable debug mode")
    
    args = parser.parse_args()
    
    print("🤖 Z-WAIF Avatar System Dashboard")
    print("=" * 40)
    
    try:
        from utils.avatar_system_manager import AvatarSystemManager
        from utils.enhanced_logging import avatar_logger, LogLevel
        
        async def run_dashboard():
            manager = AvatarSystemManager()
            
            if not args.no_init:
                print("Initializing avatar systems...")
                status = await manager.initialize_all_systems(enable_dashboard=True)
                
                print(f"✓ Avatar systems initialized: {status['overall_health']:.1%} health")
                print(f"✓ Active components: {status['active_components']}/{status['total_components']}")
                
                if status['errors']:
                    print("\n⚠️  Component errors:")
                    for error in status['errors']:
                        print(f"   • {error}")
            
            print(f"\n🚀 Starting dashboard on http://{args.host}:{args.port}")
            print("Press Ctrl+C to stop the dashboard")
            
            manager.start_dashboard(args.host, args.port)
        
        asyncio.run(run_dashboard())
        
    except KeyboardInterrupt:
        print("\n🛑 Dashboard stopped by user")
    except ImportError as e:
        print(f"❌ Import error: {e}")
        print("Make sure all required dependencies are installed:")
        print("   pip install dash plotly pandas")
    except Exception as e:
        print(f"❌ Error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main() 