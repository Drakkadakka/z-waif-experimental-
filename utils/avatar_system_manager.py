"""
Avatar System Manager for Z-WAIF
Central coordinator for all avatar-related components including VTube Studio, VNyan,
Unified Controller, Emotion Detection, Configuration, Logging, Dashboard, and Testing.
"""

import os
import sys
import asyncio
import threading
from typing import Dict, Any, Optional, List
from pathlib import Path
import time
from datetime import datetime

# Import all avatar system components
from .enhanced_logging import avatar_logger, LogLevel, LogCategory
from .avatar_config_manager import get_config, global_config_manager
from .emotion_detection_engine import emotion_engine
from .unified_avatar_controller import get_unified_controller, unified_process_speech

# Optional components with fallbacks
try:
    from .avatar_dashboard import create_dashboard, dashboard
    DASHBOARD_AVAILABLE = True
except ImportError:
    DASHBOARD_AVAILABLE = False

try:
    from .avatar_testing_suite import test_framework, run_quick_tests
    TESTING_AVAILABLE = True
except ImportError:
    TESTING_AVAILABLE = False

try:
    from .vnyan_integration import VNyanIntegration
    VNYAN_AVAILABLE = True
except ImportError:
    VNYAN_AVAILABLE = False

try:
    from .advanced_vtube_controller import get_controller as get_vtube_controller
    VTUBE_AVAILABLE = True
except ImportError:
    VTUBE_AVAILABLE = False

class AvatarSystemStatus:
    """Track system status and health"""
    
    def __init__(self):
        self.components = {
            'config_manager': False,
            'emotion_engine': False,
            'unified_controller': False,
            'vtube_controller': False,
            'vnyan_integration': False,
            'dashboard': False,
            'testing_suite': False
        }
        self.startup_time = None
        self.last_health_check = None
        self.errors = []
        self.warnings = []
    
    def set_component_status(self, component: str, status: bool, message: str = ""):
        """Update component status"""
        self.components[component] = status
        if not status and message:
            self.errors.append(f"{component}: {message}")
    
    def get_overall_status(self) -> Dict[str, Any]:
        """Get overall system status"""
        active_components = sum(1 for status in self.components.values() if status)
        total_components = len(self.components)
        
        return {
            'overall_health': active_components / total_components,
            'active_components': active_components,
            'total_components': total_components,
            'components': self.components.copy(),
            'uptime': time.time() - self.startup_time if self.startup_time else 0,
            'errors': self.errors.copy(),
            'warnings': self.warnings.copy(),
            'last_health_check': self.last_health_check
        }

class AvatarSystemManager:
    """Central manager for all avatar system components"""
    
    def __init__(self):
        self.status = AvatarSystemStatus()
        self.config = None
        self.unified_controller = None
        self.vtube_controller = None
        self.vnyan_integration = None
        self.dashboard_instance = None
        self.running = False
        self.health_check_interval = 30  # seconds
        self.health_check_thread = None
        
        avatar_logger.system(LogLevel.INFO, "Avatar System Manager initialized")
    
    async def initialize_all_systems(self, enable_dashboard: bool = False, enable_testing: bool = False):
        """Initialize all avatar system components"""
        self.status.startup_time = time.time()
        avatar_logger.system(LogLevel.INFO, "Starting avatar systems initialization...")
        
        # 1. Configuration Manager
        await self._initialize_config()
        
        # 2. Emotion Detection Engine
        await self._initialize_emotion_engine()
        
        # 3. VTube Studio Controller
        await self._initialize_vtube_controller()
        
        # 4. VNyan Integration
        await self._initialize_vnyan_integration()
        
        # 5. Unified Avatar Controller
        await self._initialize_unified_controller()
        
        # 6. Dashboard (optional)
        if enable_dashboard:
            await self._initialize_dashboard()
        
        # 7. Testing Suite (optional)
        if enable_testing:
            await self._initialize_testing()
        
        # Start health monitoring
        self._start_health_monitoring()
        
        # Final status
        status = self.status.get_overall_status()
        avatar_logger.system(LogLevel.INFO, 
                           f"Avatar systems initialization completed: "
                           f"{status['active_components']}/{status['total_components']} components active "
                           f"({status['overall_health']:.1%} health)")
        
        if status['errors']:
            for error in status['errors']:
                avatar_logger.system(LogLevel.WARNING, f"Component error: {error}")
        
        self.running = True
        return status
    
    async def _initialize_config(self):
        """Initialize configuration manager"""
        try:
            self.config = get_config()
            avatar_logger.system(LogLevel.INFO, "Configuration manager initialized")
            self.status.set_component_status('config_manager', True)
        except Exception as e:
            avatar_logger.system(LogLevel.ERROR, f"Configuration manager initialization failed: {e}")
            self.status.set_component_status('config_manager', False, str(e))
    
    async def _initialize_emotion_engine(self):
        """Initialize emotion detection engine"""
        try:
            # Emotion engine is initialized on import
            avatar_logger.system(LogLevel.INFO, "Emotion detection engine initialized")
            self.status.set_component_status('emotion_engine', True)
        except Exception as e:
            avatar_logger.system(LogLevel.ERROR, f"Emotion detection engine initialization failed: {e}")
            self.status.set_component_status('emotion_engine', False, str(e))
    
    async def _initialize_vtube_controller(self):
        """Initialize VTube Studio controller"""
        if not VTUBE_AVAILABLE:
            avatar_logger.system(LogLevel.WARNING, "VTube Studio controller not available")
            self.status.set_component_status('vtube_controller', False, "Not available")
            return
        
        try:
            if self.config and self.config.vtube.enabled:
                self.vtube_controller = await get_vtube_controller()
                if self.vtube_controller:
                    avatar_logger.system(LogLevel.INFO, "VTube Studio controller initialized")
                    self.status.set_component_status('vtube_controller', True)
                else:
                    avatar_logger.system(LogLevel.WARNING, "VTube Studio controller failed to initialize")
                    self.status.set_component_status('vtube_controller', False, "Initialization failed")
            else:
                avatar_logger.system(LogLevel.INFO, "VTube Studio controller disabled in configuration")
                self.status.set_component_status('vtube_controller', False, "Disabled")
        except Exception as e:
            avatar_logger.system(LogLevel.ERROR, f"VTube Studio controller initialization failed: {e}")
            self.status.set_component_status('vtube_controller', False, str(e))
    
    async def _initialize_vnyan_integration(self):
        """Initialize VNyan integration"""
        if not VNYAN_AVAILABLE:
            avatar_logger.system(LogLevel.WARNING, "VNyan integration not available")
            self.status.set_component_status('vnyan_integration', False, "Not available")
            return
        
        try:
            if self.config and self.config.vnyan.enabled:
                self.vnyan_integration = VNyanIntegration()
                await self.vnyan_integration.initialize()
                
                if self.vnyan_integration.connected:
                    avatar_logger.system(LogLevel.INFO, "VNyan integration initialized")
                    self.status.set_component_status('vnyan_integration', True)
                else:
                    avatar_logger.system(LogLevel.WARNING, "VNyan integration not connected")
                    self.status.set_component_status('vnyan_integration', False, "Not connected")
            else:
                avatar_logger.system(LogLevel.INFO, "VNyan integration disabled in configuration")
                self.status.set_component_status('vnyan_integration', False, "Disabled")
        except Exception as e:
            avatar_logger.system(LogLevel.ERROR, f"VNyan integration initialization failed: {e}")
            self.status.set_component_status('vnyan_integration', False, str(e))
    
    async def _initialize_unified_controller(self):
        """Initialize unified avatar controller"""
        try:
            self.unified_controller = await get_unified_controller()
            if self.unified_controller:
                avatar_logger.system(LogLevel.INFO, "Unified avatar controller initialized")
                self.status.set_component_status('unified_controller', True)
            else:
                avatar_logger.system(LogLevel.WARNING, "Unified avatar controller failed to initialize")
                self.status.set_component_status('unified_controller', False, "Initialization failed")
        except Exception as e:
            avatar_logger.system(LogLevel.ERROR, f"Unified avatar controller initialization failed: {e}")
            self.status.set_component_status('unified_controller', False, str(e))
    
    async def _initialize_dashboard(self):
        """Initialize avatar dashboard"""
        if not DASHBOARD_AVAILABLE:
            avatar_logger.system(LogLevel.WARNING, "Dashboard not available")
            self.status.set_component_status('dashboard', False, "Not available")
            return
        
        try:
            self.dashboard_instance = create_dashboard()
            if self.dashboard_instance:
                avatar_logger.system(LogLevel.INFO, "Avatar dashboard initialized")
                self.status.set_component_status('dashboard', True)
            else:
                avatar_logger.system(LogLevel.WARNING, "Dashboard initialization failed")
                self.status.set_component_status('dashboard', False, "Initialization failed")
        except Exception as e:
            avatar_logger.system(LogLevel.ERROR, f"Dashboard initialization failed: {e}")
            self.status.set_component_status('dashboard', False, str(e))
    
    async def _initialize_testing(self):
        """Initialize testing suite"""
        if not TESTING_AVAILABLE:
            avatar_logger.system(LogLevel.WARNING, "Testing suite not available")
            self.status.set_component_status('testing_suite', False, "Not available")
            return
        
        try:
            # Run quick tests to verify system
            results = run_quick_tests()
            total_tests = sum(len(suite_results) for suite_results in results.values())
            passed_tests = sum(
                sum(1 for r in suite_results if r.status.value == 'passed')
                for suite_results in results.values()
            )
            
            if passed_tests == total_tests:
                avatar_logger.system(LogLevel.INFO, f"Testing suite verified: {passed_tests}/{total_tests} tests passed")
                self.status.set_component_status('testing_suite', True)
            else:
                avatar_logger.system(LogLevel.WARNING, f"Testing suite partial success: {passed_tests}/{total_tests} tests passed")
                self.status.set_component_status('testing_suite', False, f"{total_tests - passed_tests} tests failed")
            
        except Exception as e:
            avatar_logger.system(LogLevel.ERROR, f"Testing suite initialization failed: {e}")
            self.status.set_component_status('testing_suite', False, str(e))
    
    def _start_health_monitoring(self):
        """Start background health monitoring"""
        if self.health_check_thread:
            return
        
        self.health_check_thread = threading.Thread(target=self._health_check_loop, daemon=True)
        self.health_check_thread.start()
        avatar_logger.system(LogLevel.DEBUG, "Health monitoring started")
    
    def _health_check_loop(self):
        """Background health check loop"""
        while self.running:
            try:
                self._perform_health_check()
                time.sleep(self.health_check_interval)
            except Exception as e:
                avatar_logger.system(LogLevel.ERROR, f"Health check error: {e}")
                time.sleep(self.health_check_interval * 2)  # Wait longer on error
    
    def _perform_health_check(self):
        """Perform system health check"""
        self.status.last_health_check = time.time()
        
        # Check unified controller
        if self.unified_controller:
            try:
                status = self.unified_controller.get_status()
                if not status.get('running', False):
                    avatar_logger.system(LogLevel.WARNING, "Unified controller not running")
            except Exception as e:
                avatar_logger.system(LogLevel.ERROR, f"Unified controller health check failed: {e}")
        
        # Check VNyan integration
        if self.vnyan_integration:
            try:
                if not self.vnyan_integration.connected:
                    avatar_logger.system(LogLevel.WARNING, "VNyan integration disconnected")
            except Exception as e:
                avatar_logger.system(LogLevel.ERROR, f"VNyan health check failed: {e}")
        
        # Check VTube controller
        if self.vtube_controller:
            try:
                if not self.vtube_controller.connected:
                    avatar_logger.system(LogLevel.WARNING, "VTube controller disconnected")
            except Exception as e:
                avatar_logger.system(LogLevel.ERROR, f"VTube health check failed: {e}")
    
    async def process_speech_message(self, message: str, context: Optional[Dict[str, Any]] = None):
        """Process speech message through the avatar system"""
        try:
            if self.unified_controller:
                await unified_process_speech(message, context=context)
            else:
                avatar_logger.system(LogLevel.WARNING, "No unified controller available for speech processing")
        except Exception as e:
            avatar_logger.system(LogLevel.ERROR, f"Speech processing failed: {e}")
    
    def get_system_status(self) -> Dict[str, Any]:
        """Get comprehensive system status"""
        return self.status.get_overall_status()
    
    def start_dashboard(self, host: str = "localhost", port: int = 8050):
        """Start the dashboard server"""
        if self.dashboard_instance:
            try:
                avatar_logger.system(LogLevel.INFO, f"Starting dashboard on http://{host}:{port}")
                self.dashboard_instance.run(debug=False)
            except Exception as e:
                avatar_logger.system(LogLevel.ERROR, f"Dashboard startup failed: {e}")
        else:
            avatar_logger.system(LogLevel.ERROR, "Dashboard not initialized")
    
    async def shutdown(self):
        """Graceful shutdown of all systems"""
        avatar_logger.system(LogLevel.INFO, "Shutting down avatar systems...")
        
        self.running = False
        
        # Stop health monitoring
        if self.health_check_thread:
            self.health_check_thread.join(timeout=2)
        
        # Shutdown components
        if self.unified_controller:
            try:
                await self.unified_controller.shutdown()
            except Exception as e:
                avatar_logger.system(LogLevel.ERROR, f"Unified controller shutdown error: {e}")
        
        if self.vnyan_integration:
            try:
                await self.vnyan_integration.shutdown()
            except Exception as e:
                avatar_logger.system(LogLevel.ERROR, f"VNyan shutdown error: {e}")
        
        if self.vtube_controller:
            try:
                await self.vtube_controller.shutdown()
            except Exception as e:
                avatar_logger.system(LogLevel.ERROR, f"VTube shutdown error: {e}")
        
        avatar_logger.system(LogLevel.INFO, "Avatar systems shutdown completed")

# Global system manager instance
avatar_system_manager = AvatarSystemManager()

# Convenience functions
async def initialize_avatar_systems(enable_dashboard: bool = False, enable_testing: bool = False):
    """Initialize all avatar systems"""
    return await avatar_system_manager.initialize_all_systems(enable_dashboard, enable_testing)

async def process_message(message: str, context: Optional[Dict[str, Any]] = None):
    """Process message through avatar system"""
    await avatar_system_manager.process_speech_message(message, context)

def get_system_status():
    """Get system status"""
    return avatar_system_manager.get_system_status()

def start_dashboard(host: str = "localhost", port: int = 8050):
    """Start dashboard"""
    avatar_system_manager.start_dashboard(host, port)

async def shutdown_systems():
    """Shutdown all systems"""
    await avatar_system_manager.shutdown()

# CLI interface for standalone usage
def main():
    """CLI interface for avatar system manager"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Z-WAIF Avatar System Manager")
    parser.add_argument("--dashboard", action="store_true", help="Enable dashboard")
    parser.add_argument("--testing", action="store_true", help="Enable testing suite")
    parser.add_argument("--dashboard-only", action="store_true", help="Run dashboard only")
    parser.add_argument("--test-only", action="store_true", help="Run tests only")
    parser.add_argument("--status", action="store_true", help="Show system status")
    parser.add_argument("--host", default="localhost", help="Dashboard host")
    parser.add_argument("--port", type=int, default=8050, help="Dashboard port")
    
    args = parser.parse_args()
    
    async def run():
        if args.test_only:
            if TESTING_AVAILABLE:
                results = run_quick_tests()
                total = sum(len(suite_results) for suite_results in results.values())
                passed = sum(
                    sum(1 for r in suite_results if r.status.value == 'passed')
                    for suite_results in results.values()
                )
                print(f"Test Results: {passed}/{total} passed")
                return passed == total
            else:
                print("Testing suite not available")
                return False
        
        elif args.dashboard_only:
            if DASHBOARD_AVAILABLE:
                dashboard_instance = create_dashboard(args.host, args.port)
                if dashboard_instance:
                    dashboard_instance.run()
                else:
                    print("Failed to create dashboard")
                    return False
            else:
                print("Dashboard not available")
                return False
        
        elif args.status:
            await initialize_avatar_systems(args.dashboard, args.testing)
            status = get_system_status()
            
            print(f"Avatar System Status:")
            print(f"  Overall Health: {status['overall_health']:.1%}")
            print(f"  Active Components: {status['active_components']}/{status['total_components']}")
            print(f"  Uptime: {status['uptime']:.1f} seconds")
            
            print(f"\nComponent Status:")
            for component, active in status['components'].items():
                status_str = "✓ Active" if active else "✗ Inactive"
                print(f"  {component}: {status_str}")
            
            if status['errors']:
                print(f"\nErrors:")
                for error in status['errors']:
                    print(f"  • {error}")
            
            return status['overall_health'] > 0.5
        
        else:
            # Full initialization
            status = await initialize_avatar_systems(args.dashboard, args.testing)
            
            if args.dashboard and status['components']['dashboard']:
                print(f"Starting dashboard on http://{args.host}:{args.port}")
                start_dashboard(args.host, args.port)
            
            return status['overall_health'] > 0.5
    
    # Run async function
    try:
        success = asyncio.run(run())
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\nShutdown requested...")
        asyncio.run(shutdown_systems())
        sys.exit(0)
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)

# Export main components
__all__ = [
    'AvatarSystemManager', 'AvatarSystemStatus', 'avatar_system_manager',
    'initialize_avatar_systems', 'process_message', 'get_system_status',
    'start_dashboard', 'shutdown_systems'
]

if __name__ == "__main__":
    main() 