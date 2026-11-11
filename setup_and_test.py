#!/usr/bin/env python3
"""
Enhanced Setup and Test Script for Z-Waif
This script performs comprehensive system validation and error checking
"""

import os
import sys
import json
import asyncio
import logging
import requests
import subprocess
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass
from datetime import datetime
from dotenv import load_dotenv
load_dotenv()

@dataclass
class SystemCheck:
    name: str
    status: bool
    message: str
    severity: str = "info"

class SystemValidator:
    def __init__(self):
        self.checks: List[SystemCheck] = []
        self.logger = logging.getLogger(__name__)
        self.setup_logging()
        
    def setup_logging(self):
        """Setup logging configuration"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler('system_validation.log'),
                logging.StreamHandler(sys.stdout)
            ]
        )
    
    def add_check(self, check: SystemCheck):
        """Add a system check result"""
        self.checks.append(check)
        level = getattr(logging, check.severity.upper())
        self.logger.log(level, f"{check.name}: {check.message}")
    
    def check_python_version(self) -> SystemCheck:
        """Check Python version compatibility"""
        version = sys.version_info
        if version.major == 3 and version.minor >= 8:
            return SystemCheck(
                name="Python Version",
                status=True,
                message=f"Python {version.major}.{version.minor}.{version.micro} is compatible"
            )
        else:
            return SystemCheck(
                name="Python Version",
                status=False,
                message=f"Python {version.major}.{version.minor}.{version.micro} is not compatible. Requires Python 3.8+",
                severity="error"
            )
    
    def check_required_files(self) -> List[SystemCheck]:
        """Check for required configuration files"""
        checks = []
        required_files = [
            "requirements.txt",
            "main.py",
            "API/Oogabooga_Api_Support.py",
            "utils/",
            "Configurables/SoftReset.json"
        ]
        
        for file_path in required_files:
            if os.path.exists(file_path):
                checks.append(SystemCheck(
                    name=f"File: {file_path}",
                    status=True,
                    message=f"Found {file_path}"
                ))
            else:
                checks.append(SystemCheck(
                    name=f"File: {file_path}",
                    status=False,
                    message=f"Missing {file_path}",
                    severity="error"
                ))
        
        return checks
    
    def check_environment_variables(self) -> List[SystemCheck]:
        """Check for required environment variables"""
        checks = []
        required_vars = [
            "CHARACTER_CARD",
            "YOUR_NAME",
            "TOKEN_LIMIT",
            "MESSAGE_PAIR_LIMIT"
        ]
        
        for var in required_vars:
            value = os.environ.get(var)
            if value:
                checks.append(SystemCheck(
                    name=f"Env Var: {var}",
                    status=True,
                    message=f"Set to: {value[:20]}{'...' if len(value) > 20 else ''}"
                ))
            else:
                checks.append(SystemCheck(
                    name=f"Env Var: {var}",
                    status=False,
                    message=f"Not set",
                    severity="warning"
                ))
        
        return checks
    
    def check_oogabooga_connection(self) -> SystemCheck:
        """Check if Oogabooga API is accessible"""
        try:
            response = requests.get("http://127.0.0.1:5000/v1/engines/", timeout=5, verify=False)
            if response.status_code == 200:
                return SystemCheck(
                    name="Oogabooga API",
                    status=True,
                    message="Oogabooga API is accessible"
                )
            else:
                return SystemCheck(
                    name="Oogabooga API",
                    status=False,
                    message=f"Oogabooga API returned status {response.status_code}",
                    severity="warning"
                )
        except requests.exceptions.ConnectionError:
            return SystemCheck(
                name="Oogabooga API",
                status=False,
                message="Cannot connect to Oogabooga API. Please ensure it's running on port 5000",
                severity="warning"
            )
        except Exception as e:
            return SystemCheck(
                name="Oogabooga API",
                status=False,
                message=f"Error checking Oogabooga API: {e}",
                severity="warning"
            )
    
    def check_vtube_studio_connection(self) -> SystemCheck:
        """Check if VTube Studio API is accessible"""
        try:
            response = requests.get("http://127.0.0.1:8001", timeout=5)
            if response.status_code == 200:
                return SystemCheck(
                    name="VTube Studio API",
                    status=True,
                    message="VTube Studio API is accessible"
                )
            else:
                return SystemCheck(
                    name="VTube Studio API",
                    status=False,
                    message=f"VTube Studio API returned status {response.status_code}",
                    severity="warning"
                )
        except requests.exceptions.ConnectionError:
            return SystemCheck(
                name="VTube Studio API",
                status=False,
                message="Cannot connect to VTube Studio API. Please ensure it's running on port 8001",
                severity="warning"
            )
        except Exception as e:
            return SystemCheck(
                name="VTube Studio API",
                status=False,
                message=f"Error checking VTube Studio API: {e}",
                severity="warning"
            )
    
    def check_dependencies(self) -> List[SystemCheck]:
        """Check if required Python packages are installed"""
        checks = []
        required_packages = [
            "requests",
            "colorama",
            "humanize",
            "emoji",
            "dotenv",
            "numpy",
            "asyncio"
        ]
        
        for package in required_packages:
            try:
                __import__(package.replace("-", "_"))
                checks.append(SystemCheck(
                    name=f"Package: {package}",
                    status=True,
                    message=f"Package {package} is installed"
                ))
            except ImportError:
                checks.append(SystemCheck(
                    name=f"Package: {package}",
                    status=False,
                    message=f"Package {package} is not installed",
                    severity="warning"
                ))
        
        return checks
    
    def check_disk_space(self) -> SystemCheck:
        """Check available disk space"""
        try:
            # Use shutil.disk_usage for cross-platform compatibility
            import shutil
            total, used, free = shutil.disk_usage('.')
            free_space_gb = free / (1024**3)
            
            if free_space_gb > 10:
                return SystemCheck(
                    name="Disk Space",
                    status=True,
                    message=f"Available disk space: {free_space_gb:.1f} GB"
                )
            else:
                return SystemCheck(
                    name="Disk Space",
                    status=False,
                    message=f"Low disk space: {free_space_gb:.1f} GB available",
                    severity="warning"
                )
        except Exception as e:
            return SystemCheck(
                name="Disk Space",
                status=False,
                message=f"Error checking disk space: {e}",
                severity="warning"
            )
    
    def run_all_checks(self) -> Dict[str, Any]:
        """Run all system checks"""
        self.logger.info("Starting comprehensive system validation...")
        
        # Run all checks
        self.add_check(self.check_python_version())
        
        for check in self.check_required_files():
            self.add_check(check)
        
        for check in self.check_environment_variables():
            self.add_check(check)
        
        self.add_check(self.check_oogabooga_connection())
        self.add_check(self.check_vtube_studio_connection())
        
        for check in self.check_dependencies():
            self.add_check(check)
        
        self.add_check(self.check_disk_space())
        
        # Compile results
        total_checks = len(self.checks)
        passed_checks = sum(1 for check in self.checks if check.status)
        failed_checks = total_checks - passed_checks
        
        critical_errors = [check for check in self.checks 
                          if not check.status and check.severity == "error"]
        
        warnings = [check for check in self.checks 
                   if not check.status and check.severity == "warning"]
        
        results = {
            "timestamp": datetime.now().isoformat(),
            "total_checks": total_checks,
            "passed_checks": passed_checks,
            "failed_checks": failed_checks,
            "critical_errors": len(critical_errors),
            "warnings": len(warnings),
            "checks": [vars(check) for check in self.checks],
            "system_ready": len(critical_errors) == 0
        }
        
        # Log summary
        self.logger.info(f"System validation complete:")
        self.logger.info(f"  Total checks: {total_checks}")
        self.logger.info(f"  Passed: {passed_checks}")
        self.logger.info(f"  Failed: {failed_checks}")
        self.logger.info(f"  Critical errors: {len(critical_errors)}")
        self.logger.info(f"  Warnings: {len(warnings)}")
        self.logger.info(f"  System ready: {results['system_ready']}")
        
        return results
    
    def save_results(self, results: Dict[str, Any], filename: str = "system_validation_results.json"):
        """Save validation results to file"""
        try:
            with open(filename, 'w') as f:
                json.dump(results, f, indent=2, default=str)
            self.logger.info(f"Validation results saved to {filename}")
        except Exception as e:
            self.logger.error(f"Failed to save validation results: {e}")
    
    def print_summary(self, results: Dict[str, Any]):
        """Print a human-readable summary"""
        print("\n" + "="*60)
        print("Z-WAIF SYSTEM VALIDATION SUMMARY")
        print("="*60)
        print(f"Timestamp: {results['timestamp']}")
        print(f"Total Checks: {results['total_checks']}")
        print(f"Passed: {results['passed_checks']}")
        print(f"Failed: {results['failed_checks']}")
        print(f"Critical Errors: {results['critical_errors']}")
        print(f"Warnings: {results['warnings']}")
        print(f"System Ready: {'✓ YES' if results['system_ready'] else '✗ NO'}")
        
        if results['critical_errors'] > 0:
            print("\nCRITICAL ERRORS:")
            for check in results['checks']:
                if not check['status'] and check['severity'] == 'error':
                    print(f"  ✗ {check['name']}: {check['message']}")
        
        if results['warnings'] > 0:
            print("\nWARNINGS:")
            for check in results['checks']:
                if not check['status'] and check['severity'] == 'warning':
                    print(f"  ⚠ {check['name']}: {check['message']}")
        
        print("="*60)

def main():
    """Main function to run system validation"""
    validator = SystemValidator()
    
    try:
        # Run all checks
        results = validator.run_all_checks()
        
        # Save results
        validator.save_results(results)
        
        # Print summary
        validator.print_summary(results)
        
        # Return appropriate exit code
        if results['system_ready']:
            print("\n✓ System is ready to run Z-Waif!")
            return 0
        else:
            print("\n✗ System has critical errors that need to be resolved.")
            return 1
            
    except Exception as e:
        print(f"Error during system validation: {e}")
        return 1

if __name__ == "__main__":
    sys.exit(main()) 