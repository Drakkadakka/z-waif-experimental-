"""
Enhanced Logging System for Z-WAIF Avatar Integration
Provides comprehensive logging for VTube Studio, VNyan, and Unified Avatar Controller
with performance metrics, debug modes, and structured output.
"""

import logging
import json
import time
import os
import threading
from datetime import datetime
from typing import Dict, Any, Optional, List
from functools import wraps
from pathlib import Path
import traceback
from dataclasses import dataclass, asdict
from enum import Enum

class LogLevel(Enum):
    """Enhanced log levels for avatar systems"""
    TRACE = 5
    DEBUG = 10
    INFO = 20
    WARNING = 30
    ERROR = 40
    CRITICAL = 50

class LogCategory(Enum):
    """Log categories for better organization"""
    SYSTEM = "system"
    VTUBE = "vtube"
    VNYAN = "vnyan"
    UNIFIED = "unified"
    EMOTION = "emotion"
    PERFORMANCE = "performance"
    CONNECTION = "connection"
    ANIMATION = "animation"
    ERROR = "error"

@dataclass
class LogEntry:
    """Structured log entry"""
    timestamp: float
    level: str
    category: str
    message: str
    module: str
    function: str
    line: int
    thread_id: str
    performance_data: Optional[Dict[str, Any]] = None
    context: Optional[Dict[str, Any]] = None
    stack_trace: Optional[str] = None

class AvatarLogger:
    """Enhanced logger for avatar systems"""
    
    def __init__(self, name: str = "Z-WAIF-Avatar"):
        self.name = name
        self.logger = logging.getLogger(name)
        self.logger.setLevel(logging.DEBUG)
    
        # Performance tracking
        self.performance_data: Dict[str, List[float]] = {}
        self.function_calls: Dict[str, int] = {}
        self.error_counts: Dict[str, int] = {}
    
        # Thread safety
        self._lock = threading.Lock()
    
        # Log storage
        self.recent_logs: List[LogEntry] = []
        self.max_recent_logs = 1000
    
        # Debug mode settings
        self.debug_mode = os.getenv('AVATAR_DEBUG_MODE', 'false').lower() == 'true'
        self.log_performance = os.getenv('AVATAR_LOG_PERFORMANCE', 'true').lower() == 'true'
        self.log_to_file = os.getenv('AVATAR_LOG_TO_FILE', 'true').lower() == 'true'
    
        # Setup handlers
        self._setup_handlers()
        
    def _setup_handlers(self):
        """Setup logging handlers"""
        # Clear existing handlers
        self.logger.handlers.clear()
        
        # Console handler with colors
        console_handler = logging.StreamHandler()
        console_formatter = ColoredFormatter(
            '%(asctime)s - %(name)s - %(levelname)s - [%(category)s] - %(message)s'
        )
        console_handler.setFormatter(console_formatter)
        self.logger.addHandler(console_handler)
        
        # File handler for detailed logs
        if self.log_to_file:
            log_dir = Path("logs")
            log_dir.mkdir(exist_ok=True)
            
            file_handler = logging.FileHandler(log_dir / "avatar_system.log")
            file_formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - [%(category)s] - %(module)s:%(funcName)s:%(lineno)d - %(message)s'
            )
            file_handler.setFormatter(file_formatter)
            self.logger.addHandler(file_handler)
            
            # JSON structured log file
            json_handler = logging.FileHandler(log_dir / "avatar_system.jsonl")
            json_formatter = JSONFormatter()
            json_handler.setFormatter(json_formatter)
            self.logger.addHandler(json_handler)
    
    def log(self, level: LogLevel, category: LogCategory, message: str, 
            context: Optional[Dict[str, Any]] = None, **kwargs):
        """Enhanced logging with context and performance data"""
        
        # Get caller information
        frame = traceback.extract_stack()[-2]
        
        # Create structured log entry
        entry = LogEntry(
            timestamp=time.time(),
            level=level.name,
            category=category.value,
            message=message,
            module=frame.filename.split('/')[-1],
            function=frame.name,
            line=frame.lineno,
            thread_id=threading.current_thread().name,
            context=context or {}
        )
        
        # Add to recent logs
        with self._lock:
            self.recent_logs.append(entry)
            if len(self.recent_logs) > self.max_recent_logs:
                self.recent_logs.pop(0)
        
        # Log using standard logger
        extra_data = {
            'category': category.value,
            'src_module': entry.module,
            'context': context or {},
            'thread_id': entry.thread_id
        }
        
        if level == LogLevel.TRACE and self.debug_mode:
            self.logger.debug(message, extra=extra_data)
        elif level == LogLevel.DEBUG:
            self.logger.debug(message, extra=extra_data)
        elif level == LogLevel.INFO:
            self.logger.info(message, extra=extra_data)
        elif level == LogLevel.WARNING:
            self.logger.warning(message, extra=extra_data)
        elif level == LogLevel.ERROR:
            self.logger.error(message, extra=extra_data)
            self._track_error(category.value)
        elif level == LogLevel.CRITICAL:
            self.logger.critical(message, extra=extra_data)
            self._track_error(category.value)
    
    def _track_error(self, category: str):
        """Track error occurrences"""
        with self._lock:
            self.error_counts[category] = self.error_counts.get(category, 0) + 1
    
    def performance_timer(self, category: LogCategory, operation: str):
        """Context manager for performance timing"""
        return PerformanceTimer(self, category, operation)
    
    def track_performance(self, category: LogCategory, operation: str, 
                         duration: float, additional_data: Optional[Dict[str, Any]] = None):
        """Track performance metrics"""
        if not self.log_performance:
            return
            
        key = f"{category.value}_{operation}"
        
        with self._lock:
            if key not in self.performance_data:
                self.performance_data[key] = []
            self.performance_data[key].append(duration)
            
            # Keep only recent performance data
            if len(self.performance_data[key]) > 100:
                self.performance_data[key].pop(0)
        
        # Log performance if significant
        if duration > 0.1:  # Log operations taking more than 100ms
            self.log(
                LogLevel.WARNING if duration > 1.0 else LogLevel.DEBUG,
                LogCategory.PERFORMANCE,
                f"{operation} took {duration:.3f}s",
                context={'duration': duration, 'operation': operation, **(additional_data or {})}
            )
    
    def get_performance_stats(self) -> Dict[str, Dict[str, float]]:
        """Get performance statistics"""
        stats = {}
        
        with self._lock:
            for key, durations in self.performance_data.items():
                if durations:
                    stats[key] = {
                        'count': len(durations),
                        'avg': sum(durations) / len(durations),
                        'min': min(durations),
                        'max': max(durations),
                        'recent': durations[-1] if durations else 0
                    }
        
        return stats
    
    def get_error_summary(self) -> Dict[str, int]:
        """Get error count summary"""
        with self._lock:
            return dict(self.error_counts)
    
    def get_recent_logs(self, count: int = 50, category: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get recent log entries"""
        with self._lock:
            logs = self.recent_logs[-count:] if not category else [
                log for log in self.recent_logs[-count:] if log.category == category
            ]
            return [asdict(log) for log in logs]
    
    # Convenience methods for different categories
    def system(self, level: LogLevel, message: str, **kwargs):
        self.log(level, LogCategory.SYSTEM, message, **kwargs)
    
    def vtube(self, level: LogLevel, message: str, **kwargs):
        self.log(level, LogCategory.VTUBE, message, **kwargs)
    
    def vnyan(self, level: LogLevel, message: str, **kwargs):
        self.log(level, LogCategory.VNYAN, message, **kwargs)
    
    def unified(self, level: LogLevel, message: str, **kwargs):
        self.log(level, LogCategory.UNIFIED, message, **kwargs)
    
    def emotion(self, level: LogLevel, message: str, **kwargs):
        self.log(level, LogCategory.EMOTION, message, **kwargs)
    
    def connection(self, level: LogLevel, message: str, **kwargs):
        self.log(level, LogCategory.CONNECTION, message, **kwargs)
    
    def animation(self, level: LogLevel, message: str, **kwargs):
        self.log(level, LogCategory.ANIMATION, message, **kwargs)

class PerformanceTimer:
    """Context manager for performance timing"""
    
    def __init__(self, logger: AvatarLogger, category: LogCategory, operation: str):
        self.logger = logger
        self.category = category
        self.operation = operation
        self.start_time = None
        self.additional_data = {}
    
    def __enter__(self):
        self.start_time = time.time()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.start_time:
            duration = time.time() - self.start_time
            self.logger.track_performance(self.category, self.operation, duration, self.additional_data)
    
    def add_data(self, **kwargs):
        """Add additional data to the performance log"""
        self.additional_data.update(kwargs)

class ColoredFormatter(logging.Formatter):
    """Colored console formatter"""
    
    COLORS = {
        'DEBUG': '\033[36m',      # Cyan
        'INFO': '\033[32m',       # Green
        'WARNING': '\033[33m',    # Yellow
        'ERROR': '\033[31m',      # Red
        'CRITICAL': '\033[35m',   # Magenta
        'RESET': '\033[0m'        # Reset
    }
    
    def format(self, record):
        # Add category to record if not present
        if not hasattr(record, 'category'):
            record.category = 'GENERAL'
            
        # Add color
        color = self.COLORS.get(record.levelname, self.COLORS['RESET'])
        reset = self.COLORS['RESET']
        
        # Format message with color
        formatted = super().format(record)
        return f"{color}{formatted}{reset}"

class JSONFormatter(logging.Formatter):
    """JSON formatter for structured logging"""
    
    def format(self, record):
        log_entry = {
            'timestamp': record.created,
            'level': record.levelname,
            'message': record.getMessage(),
            'module': record.filename.split('/')[-1],
            'function': record.funcName,
            'line': record.lineno,
            'thread': record.thread,
            'category': getattr(record, 'category', 'GENERAL'),
            'context': getattr(record, 'context', {})
        }
        
        if record.exc_info:
            log_entry['exception'] = self.formatException(record.exc_info)
            
        return json.dumps(log_entry)

def performance_tracker(category: LogCategory, operation: Optional[str] = None):
    """Decorator for automatic performance tracking"""
    def decorator(func):
        op_name = operation or func.__name__
        
        @wraps(func)
        def wrapper(*args, **kwargs):
            with avatar_logger.performance_timer(category, op_name) as timer:
                try:
                    result = func(*args, **kwargs)
                    timer.add_data(success=True)
                    return result
                except Exception as e:
                    timer.add_data(success=False, error=str(e))
                    avatar_logger.log(LogLevel.ERROR, category, f"Error in {op_name}: {e}")
                    raise
        return wrapper
    return decorator

def async_performance_tracker(category: LogCategory, operation: Optional[str] = None):
    """Decorator for async function performance tracking"""
    def decorator(func):
        op_name = operation or func.__name__
        
        @wraps(func)
        async def wrapper(*args, **kwargs):
            start_time = time.time()
            try:
                result = await func(*args, **kwargs)
                duration = time.time() - start_time
                avatar_logger.track_performance(category, op_name, duration, {'success': True})
                return result
            except Exception as e:
                duration = time.time() - start_time
                avatar_logger.track_performance(category, op_name, duration, {'success': False, 'error': str(e)})
                avatar_logger.log(LogLevel.ERROR, category, f"Error in {op_name}: {e}")
                raise
        return wrapper
    return decorator

# Global logger instance
avatar_logger = AvatarLogger()

# Convenience functions for backward compatibility
def log_info(message: str, category: str = "GENERAL", **kwargs):
    cat = LogCategory.SYSTEM if category == "GENERAL" else LogCategory(category.lower())
    avatar_logger.log(LogLevel.INFO, cat, message, **kwargs)

def log_error(message: str, category: str = "ERROR", **kwargs):
    cat = LogCategory.ERROR if category == "ERROR" else LogCategory(category.lower())
    avatar_logger.log(LogLevel.ERROR, cat, message, **kwargs)

def log_warning(message: str, category: str = "GENERAL", **kwargs):
    cat = LogCategory.SYSTEM if category == "GENERAL" else LogCategory(category.lower())
    avatar_logger.log(LogLevel.WARNING, cat, message, **kwargs)

def log_debug(message: str, category: str = "GENERAL", **kwargs):
    cat = LogCategory.SYSTEM if category == "GENERAL" else LogCategory(category.lower())
    avatar_logger.log(LogLevel.DEBUG, cat, message, **kwargs)

def update_debug_log(message: str):
    """Compatibility function for existing debug log updates"""
    avatar_logger.log(LogLevel.DEBUG, LogCategory.SYSTEM, message)

# Export main components
__all__ = [
    'AvatarLogger', 'LogLevel', 'LogCategory', 'PerformanceTimer',
    'performance_tracker', 'async_performance_tracker',
    'avatar_logger', 'log_info', 'log_error', 'log_warning', 'log_debug', 'update_debug_log'
] 