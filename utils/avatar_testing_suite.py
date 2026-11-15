"""
Avatar System Testing Suite for Z-WAIF
Comprehensive testing framework for VTube Studio, VNyan, and Unified Avatar Controller
with automated tests, performance benchmarks, and system validation.
"""

import os
import sys
import time
import json
import asyncio
import threading
from typing import Dict, List, Any, Optional, Callable, Tuple
from dataclasses import dataclass, field
from enum import Enum
import unittest
from pathlib import Path
import traceback
from datetime import datetime, timedelta

# Testing framework imports
try:
    import pytest
    PYTEST_AVAILABLE = True
except ImportError:
    PYTEST_AVAILABLE = False

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False

from .enhanced_logging import avatar_logger, LogLevel, LogCategory
from .avatar_config_manager import get_config, ConfigManager
from .emotion_detection_engine import emotion_engine, EmotionType, detect_emotion_from_text

class TestStatus(Enum):
    """Test execution status"""
    PENDING = "pending"
    RUNNING = "running"
    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"
    ERROR = "error"

class TestCategory(Enum):
    """Test categories"""
    UNIT = "unit"
    INTEGRATION = "integration"
    PERFORMANCE = "performance"
    STRESS = "stress"
    REGRESSION = "regression"
    MANUAL = "manual"

@dataclass
class TestResult:
    """Individual test result"""
    name: str
    category: TestCategory
    status: TestStatus
    duration: float
    message: str = ""
    details: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.now)
    traceback: Optional[str] = None

@dataclass
class TestSuite:
    """Test suite definition"""
    name: str
    description: str
    tests: List[Callable] = field(default_factory=list)
    setup_func: Optional[Callable] = None
    teardown_func: Optional[Callable] = None
    category: TestCategory = TestCategory.UNIT

class AvatarTestFramework:
    """Main testing framework for avatar systems"""
    
    def __init__(self):
        self.test_suites: Dict[str, TestSuite] = {}
        self.test_results: List[TestResult] = []
        self.current_test = None
        self.test_data_dir = Path("test_data")
        self.test_data_dir.mkdir(exist_ok=True)
        
        # Performance tracking
        self.performance_baselines: Dict[str, float] = {}
        self.load_baselines()
        
        # Mock controllers for testing
        self.mock_vtube_controller = None
        self.mock_vnyan_controller = None
        self.mock_unified_controller = None
        
        avatar_logger.system(LogLevel.INFO, "Avatar Testing Framework initialized")
    
    def register_test_suite(self, suite: TestSuite):
        """Register a test suite"""
        self.test_suites[suite.name] = suite
        avatar_logger.system(LogLevel.DEBUG, f"Registered test suite: {suite.name}")
    
    def add_test(self, suite_name: str, test_func: Callable, category: TestCategory = TestCategory.UNIT):
        """Add a test to a suite"""
        if suite_name not in self.test_suites:
            self.test_suites[suite_name] = TestSuite(
                name=suite_name,
                description=f"Auto-generated suite for {suite_name}",
                category=category
            )
        
        self.test_suites[suite_name].tests.append(test_func)
    
    def run_test_suite(self, suite_name: str) -> List[TestResult]:
        """Run a specific test suite"""
        if suite_name not in self.test_suites:
            avatar_logger.system(LogLevel.ERROR, f"Test suite '{suite_name}' not found")
            return []
        
        suite = self.test_suites[suite_name]
        suite_results = []
        
        avatar_logger.system(LogLevel.INFO, f"Running test suite: {suite.name}")
        
        # Setup
        if suite.setup_func:
            try:
                suite.setup_func()
            except Exception as e:
                avatar_logger.system(LogLevel.ERROR, f"Suite setup failed: {e}")
                return []
        
        # Run tests
        for test_func in suite.tests:
            result = self.run_single_test(test_func, suite.category)
            suite_results.append(result)
            self.test_results.append(result)
        
        # Teardown
        if suite.teardown_func:
            try:
                suite.teardown_func()
            except Exception as e:
                avatar_logger.system(LogLevel.WARNING, f"Suite teardown failed: {e}")
        
        # Summary
        passed = sum(1 for r in suite_results if r.status == TestStatus.PASSED)
        total = len(suite_results)
        avatar_logger.system(LogLevel.INFO, f"Suite '{suite_name}' completed: {passed}/{total} passed")
        
        return suite_results
    
    def run_single_test(self, test_func: Callable, category: TestCategory) -> TestResult:
        """Run a single test function"""
        test_name = test_func.__name__
        self.current_test = test_name
        
        avatar_logger.system(LogLevel.DEBUG, f"Running test: {test_name}")
        
        start_time = time.time()
        
        try:
            # Execute test
            if asyncio.iscoroutinefunction(test_func):
                # Async test
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    loop.run_until_complete(test_func())
                finally:
                    loop.close()
            else:
                # Sync test
                test_func()
            
            duration = time.time() - start_time
            
            result = TestResult(
                name=test_name,
                category=category,
                status=TestStatus.PASSED,
                duration=duration,
                message="Test passed successfully"
            )
            
            avatar_logger.system(LogLevel.DEBUG, f"Test '{test_name}' PASSED ({duration:.3f}s)")
            
        except AssertionError as e:
            duration = time.time() - start_time
            result = TestResult(
                name=test_name,
                category=category,
                status=TestStatus.FAILED,
                duration=duration,
                message=str(e),
                traceback=traceback.format_exc()
            )
            
            avatar_logger.system(LogLevel.WARNING, f"Test '{test_name}' FAILED: {e}")
            
        except Exception as e:
            duration = time.time() - start_time
            result = TestResult(
                name=test_name,
                category=category,
                status=TestStatus.ERROR,
                duration=duration,
                message=str(e),
                traceback=traceback.format_exc()
            )
            
            avatar_logger.system(LogLevel.ERROR, f"Test '{test_name}' ERROR: {e}")
        
        self.current_test = None
        return result
    
    def run_all_tests(self) -> Dict[str, List[TestResult]]:
        """Run all registered test suites"""
        all_results = {}
        
        avatar_logger.system(LogLevel.INFO, f"Running all test suites ({len(self.test_suites)} suites)")
        
        for suite_name in self.test_suites:
            all_results[suite_name] = self.run_test_suite(suite_name)
        
        # Generate summary
        self.generate_test_report(all_results)
        
        return all_results
    
    def generate_test_report(self, results: Dict[str, List[TestResult]]):
        """Generate comprehensive test report"""
        total_tests = sum(len(suite_results) for suite_results in results.values())
        total_passed = sum(
            sum(1 for r in suite_results if r.status == TestStatus.PASSED)
            for suite_results in results.values()
        )
        total_failed = sum(
            sum(1 for r in suite_results if r.status == TestStatus.FAILED)
            for suite_results in results.values()
        )
        total_errors = sum(
            sum(1 for r in suite_results if r.status == TestStatus.ERROR)
            for suite_results in results.values()
        )
        
        # Create report
        report = {
            'timestamp': datetime.now().isoformat(),
            'summary': {
                'total_tests': total_tests,
                'passed': total_passed,
                'failed': total_failed,
                'errors': total_errors,
                'success_rate': (total_passed / total_tests * 100) if total_tests > 0 else 0
            },
            'suites': {}
        }
        
        for suite_name, suite_results in results.items():
            suite_data = {
                'tests': len(suite_results),
                'passed': sum(1 for r in suite_results if r.status == TestStatus.PASSED),
                'failed': sum(1 for r in suite_results if r.status == TestStatus.FAILED),
                'errors': sum(1 for r in suite_results if r.status == TestStatus.ERROR),
                'results': [
                    {
                        'name': r.name,
                        'status': r.status.value,
                        'duration': r.duration,
                        'message': r.message
                    }
                    for r in suite_results
                ]
            }
            report['suites'][suite_name] = suite_data
        
        # Save report
        report_file = self.test_data_dir / f"test_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2)
        
        avatar_logger.system(LogLevel.INFO, 
                           f"Test Report: {total_passed}/{total_tests} passed ({report['summary']['success_rate']:.1f}%)")
        avatar_logger.system(LogLevel.INFO, f"Full report saved to: {report_file}")
    
    def load_baselines(self):
        """Load performance baselines"""
        baseline_file = self.test_data_dir / "performance_baselines.json"
        if baseline_file.exists():
            try:
                with open(baseline_file) as f:
                    self.performance_baselines = json.load(f)
                avatar_logger.system(LogLevel.DEBUG, f"Loaded {len(self.performance_baselines)} performance baselines")
            except Exception as e:
                avatar_logger.system(LogLevel.WARNING, f"Failed to load baselines: {e}")
    
    def save_baselines(self):
        """Save performance baselines"""
        baseline_file = self.test_data_dir / "performance_baselines.json"
        try:
            with open(baseline_file, 'w') as f:
                json.dump(self.performance_baselines, f, indent=2)
            avatar_logger.system(LogLevel.DEBUG, f"Saved {len(self.performance_baselines)} performance baselines")
        except Exception as e:
            avatar_logger.system(LogLevel.ERROR, f"Failed to save baselines: {e}")
    
    def benchmark_function(self, func: Callable, name: str, iterations: int = 100) -> Dict[str, float]:
        """Benchmark a function's performance"""
        times = []
        
        for _ in range(iterations):
            start_time = time.time()
            try:
                if asyncio.iscoroutinefunction(func):
                    loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(loop)
                    try:
                        loop.run_until_complete(func())
                    finally:
                        loop.close()
                else:
                    func()
                times.append(time.time() - start_time)
            except Exception as e:
                avatar_logger.system(LogLevel.WARNING, f"Benchmark iteration failed: {e}")
        
        if not times:
            return {'avg': 0, 'min': 0, 'max': 0, 'std': 0}
        
        stats = {
            'avg': sum(times) / len(times),
            'min': min(times),
            'max': max(times),
        }
        
        if NUMPY_AVAILABLE:
            stats['std'] = float(np.std(times))
        else:
            # Calculate standard deviation manually
            mean = stats['avg']
            variance = sum((t - mean) ** 2 for t in times) / len(times)
            stats['std'] = variance ** 0.5
        
        # Update baseline if better
        if name not in self.performance_baselines or stats['avg'] < self.performance_baselines[name]:
            self.performance_baselines[name] = stats['avg']
            self.save_baselines()
        
        avatar_logger.system(LogLevel.INFO, 
                           f"Benchmark '{name}': {stats['avg']:.4f}s avg ({stats['min']:.4f}-{stats['max']:.4f}s)")
        
        return stats

# Test assertion helpers
class TestAssert:
    """Custom assertion helpers for avatar testing"""
    
    @staticmethod
    def emotion_equals(actual: EmotionType, expected: EmotionType, message: str = ""):
        """Assert emotion types are equal"""
        if actual != expected:
            raise AssertionError(f"Expected emotion {expected.value}, got {actual.value}. {message}")
    
    @staticmethod
    def confidence_above(confidence: float, threshold: float, message: str = ""):
        """Assert confidence is above threshold"""
        if confidence <= threshold:
            raise AssertionError(f"Confidence {confidence:.3f} not above threshold {threshold:.3f}. {message}")
    
    @staticmethod
    def intensity_within(intensity: float, target: float, tolerance: float = 0.1, message: str = ""):
        """Assert intensity is within tolerance of target"""
        if abs(intensity - target) > tolerance:
            raise AssertionError(f"Intensity {intensity:.3f} not within {tolerance:.3f} of {target:.3f}. {message}")
    
    @staticmethod
    def controller_connected(controller, message: str = ""):
        """Assert controller is connected"""
        if not hasattr(controller, 'connected') or not controller.connected:
            raise AssertionError(f"Controller not connected. {message}")
    
    @staticmethod
    def fps_within_range(actual_fps: int, target_fps: int, tolerance: int = 2, message: str = ""):
        """Assert FPS is within acceptable range"""
        if abs(actual_fps - target_fps) > tolerance:
            raise AssertionError(f"FPS {actual_fps} not within {tolerance} of target {target_fps}. {message}")

# Global test framework instance
test_framework = AvatarTestFramework()

# Test registration decorators
def avatar_test(suite_name: str = "default", category: TestCategory = TestCategory.UNIT):
    """Decorator to register a test function"""
    def decorator(func):
        test_framework.add_test(suite_name, func, category)
        return func
    return decorator

def performance_test(suite_name: str = "performance"):
    """Decorator for performance tests"""
    return avatar_test(suite_name, TestCategory.PERFORMANCE)

def integration_test(suite_name: str = "integration"):
    """Decorator for integration tests"""
    return avatar_test(suite_name, TestCategory.INTEGRATION)

def stress_test(suite_name: str = "stress"):
    """Decorator for stress tests"""
    return avatar_test(suite_name, TestCategory.STRESS)

# Pre-built test suites
def register_emotion_detection_tests():
    """Register emotion detection test suite"""
    
    @avatar_test("emotion_detection", TestCategory.UNIT)
    def test_emotion_detection_happy():
        """Test happy emotion detection"""
        result = detect_emotion_from_text("I am so happy and excited!")
        TestAssert.emotion_equals(result.emotion, EmotionType.HAPPY)
        TestAssert.confidence_above(result.confidence, 0.5)
    
    @avatar_test("emotion_detection", TestCategory.UNIT)
    def test_emotion_detection_sad():
        """Test sad emotion detection"""
        result = detect_emotion_from_text("I feel very sad and depressed")
        TestAssert.emotion_equals(result.emotion, EmotionType.SAD)
        TestAssert.confidence_above(result.confidence, 0.5)
    
    @avatar_test("emotion_detection", TestCategory.UNIT)
    def test_emotion_detection_angry():
        """Test angry emotion detection"""
        result = detect_emotion_from_text("I am furious and really angry!")
        TestAssert.emotion_equals(result.emotion, EmotionType.ANGRY)
        TestAssert.confidence_above(result.confidence, 0.5)
    
    @avatar_test("emotion_detection", TestCategory.UNIT)
    def test_emotion_detection_neutral():
        """Test neutral emotion detection"""
        result = detect_emotion_from_text("The weather is okay today.")
        TestAssert.emotion_equals(result.emotion, EmotionType.NEUTRAL)
    
    @avatar_test("emotion_detection", TestCategory.PERFORMANCE)
    def test_emotion_detection_performance():
        """Test emotion detection performance"""
        def detect_test():
            detect_emotion_from_text("This is a test message for performance testing")
        
        stats = test_framework.benchmark_function(detect_test, "emotion_detection", 50)
        assert stats['avg'] < 0.1, f"Emotion detection too slow: {stats['avg']:.4f}s"

def register_config_tests():
    """Register configuration system tests"""
    
    @avatar_test("config", TestCategory.UNIT)
    def test_config_loading():
        """Test configuration loading"""
        config = get_config()
        assert config is not None
        assert hasattr(config, 'vtube')
        assert hasattr(config, 'vnyan')
        assert hasattr(config, 'unified')
    
    @avatar_test("config", TestCategory.UNIT)
    def test_config_validation():
        """Test configuration validation"""
        config_manager = ConfigManager()
        config = config_manager.get_config()
        
        # Test FPS validation
        assert 1 <= config.vtube.update_fps <= 60
        assert 1 <= config.vnyan.update_fps <= 60
        assert 1 <= config.unified.fps <= 60
        
        # Test intensity validation
        assert 0.0 <= config.vtube.emotion_intensity_default <= 2.0
        assert 0.0 <= config.vnyan.emotion_intensity_default <= 2.0

def register_performance_tests():
    """Register performance test suite"""
    
    @performance_test("system_performance")
    def test_memory_usage():
        """Test system memory usage"""
        import psutil
        process = psutil.Process()
        memory_mb = process.memory_info().rss / 1024 / 1024
        
        # Should use less than 500MB under normal conditions
        assert memory_mb < 500, f"Memory usage too high: {memory_mb:.1f}MB"
    
    @performance_test("system_performance")
    def test_cpu_usage():
        """Test CPU usage during operation"""
        import psutil
        
        # Monitor CPU for 5 seconds
        cpu_samples = []
        for _ in range(5):
            cpu_samples.append(psutil.cpu_percent(interval=1))
        
        avg_cpu = sum(cpu_samples) / len(cpu_samples)
        assert avg_cpu < 50, f"CPU usage too high: {avg_cpu:.1f}%"

# Auto-register built-in test suites
register_emotion_detection_tests()
register_config_tests()
register_performance_tests()

# Convenience functions
def run_tests(suite_name: Optional[str] = None) -> Dict[str, List[TestResult]]:
    """Run tests (specific suite or all)"""
    if suite_name:
        return {suite_name: test_framework.run_test_suite(suite_name)}
    else:
        return test_framework.run_all_tests()

def run_quick_tests() -> Dict[str, List[TestResult]]:
    """Run quick unit tests only"""
    quick_suites = [name for name, suite in test_framework.test_suites.items() 
                   if suite.category == TestCategory.UNIT]
    
    results = {}
    for suite_name in quick_suites:
        results[suite_name] = test_framework.run_test_suite(suite_name)
    
    return results

def run_performance_tests() -> Dict[str, List[TestResult]]:
    """Run performance tests only"""
    perf_suites = [name for name, suite in test_framework.test_suites.items() 
                  if suite.category == TestCategory.PERFORMANCE]
    
    results = {}
    for suite_name in perf_suites:
        results[suite_name] = test_framework.run_test_suite(suite_name)
    
    return results

# CLI interface
def main():
    """Command line interface for testing"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Z-WAIF Avatar System Testing Suite")
    parser.add_argument("--suite", help="Run specific test suite")
    parser.add_argument("--quick", action="store_true", help="Run quick unit tests only")
    parser.add_argument("--performance", action="store_true", help="Run performance tests only")
    parser.add_argument("--list", action="store_true", help="List available test suites")
    
    args = parser.parse_args()
    
    if args.list:
        print("Available test suites:")
        for name, suite in test_framework.test_suites.items():
            print(f"  {name}: {suite.description} ({len(suite.tests)} tests)")
        return
    
    if args.quick:
        results = run_quick_tests()
    elif args.performance:
        results = run_performance_tests()
    elif args.suite:
        results = run_tests(args.suite)
    else:
        results = run_tests()
    
    # Print summary
    total_tests = sum(len(suite_results) for suite_results in results.values())
    total_passed = sum(
        sum(1 for r in suite_results if r.status == TestStatus.PASSED)
        for suite_results in results.values()
    )
    
    print(f"\nTest Summary: {total_passed}/{total_tests} tests passed")
    
    # Exit with error code if any tests failed
    if total_passed < total_tests:
        sys.exit(1)

# Export main components
__all__ = [
    'AvatarTestFramework', 'TestResult', 'TestSuite', 'TestStatus', 'TestCategory',
    'TestAssert', 'test_framework', 'avatar_test', 'performance_test', 'integration_test', 'stress_test',
    'run_tests', 'run_quick_tests', 'run_performance_tests'
]

if __name__ == "__main__":
    main() 