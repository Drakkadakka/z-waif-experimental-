import logging
import traceback
import asyncio
from typing import Dict, Callable, Any, Optional
from datetime import datetime, timedelta
from dataclasses import dataclass
from enum import Enum

class ErrorSeverity(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

@dataclass
class ErrorContext:
    component: str
    operation: str
    severity: ErrorSeverity
    timestamp: datetime
    error_count: int = 0
    last_error: Optional[Exception] = None
    recovery_attempts: int = 0

class ErrorBoundary:
    def __init__(self):
        self.error_contexts: Dict[str, ErrorContext] = {}
        self.recovery_strategies: Dict[str, Callable] = {}
        self.max_recovery_attempts = 3
        self.cooldown_period = timedelta(minutes=5)
        self.logger = logging.getLogger(__name__)

    @staticmethod
    def system():
        """Decorator for system-level error boundary"""
        def decorator(cls):
            original_init = cls.__init__
            def wrapped_init(self, *args, **kwargs):
                # Register the class as a system component
                ErrorBoundary().register_component(cls.__name__)
                return original_init(self, *args, **kwargs)
            cls.__init__ = wrapped_init
            return cls
        return decorator

    @staticmethod
    def component():
        """Decorator for component-level error boundary"""
        def decorator(func):
            async def wrapper(*args, **kwargs):
                try:
                    return await func(*args, **kwargs)
                except Exception as e:
                    logging.error(f"Component error in {func.__name__}: {e}")
                    # Could implement recovery logic here
                    raise
            return wrapper
        return decorator

    def register_component(self, component: str, recovery_strategy: Optional[Callable] = None):
        """Register a component for error tracking"""
        if component not in self.error_contexts:
            self.error_contexts[component] = ErrorContext(
                component=component,
                operation="",
                severity=ErrorSeverity.LOW,
                timestamp=datetime.now()
            )
        
        if recovery_strategy:
            self.recovery_strategies[component] = recovery_strategy
    
    def handle_error(self, component: str, operation: str, error: Exception, 
                    severity: ErrorSeverity = ErrorSeverity.MEDIUM) -> bool:
        """Handle an error for a specific component"""
        if component not in self.error_contexts:
            self.register_component(component)
        
        context = self.error_contexts[component]
        context.operation = operation
        context.severity = severity
        context.error_count += 1
        context.last_error = error
        context.timestamp = datetime.now()
        
        # Log the error
        self.logger.error(
            f"Error in {component}.{operation}: {error}",
            extra={
                "component": component,
                "operation": operation,
                "severity": severity.value,
                "error_count": context.error_count
            }
        )
        
        # Check if we should attempt recovery
        if self._should_attempt_recovery(context):
            return self._attempt_recovery(component, context)
        
        return False
    
    def _should_attempt_recovery(self, context: ErrorContext) -> bool:
        """Determine if recovery should be attempted"""
        if context.recovery_attempts >= self.max_recovery_attempts:
            return False
        
        # Check cooldown period
        if context.timestamp and datetime.now() - context.timestamp < self.cooldown_period:
            return False
        
        return context.component in self.recovery_strategies
    
    def _attempt_recovery(self, component: str, context: ErrorContext) -> bool:
        """Attempt to recover from an error"""
        try:
            context.recovery_attempts += 1
            self.logger.info(f"Attempting recovery for {component} (attempt {context.recovery_attempts})")
            
            strategy = self.recovery_strategies[component]
            if asyncio.iscoroutinefunction(strategy):
                # Handle async recovery strategy
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    # Schedule the recovery
                    asyncio.create_task(strategy(context.last_error))
                else:
                    # Run in new event loop
                    asyncio.run(strategy(context.last_error))
            else:
                # Handle sync recovery strategy
                strategy(context.last_error)
            
            self.logger.info(f"Recovery successful for {component}")
            return True
            
        except Exception as recovery_error:
            self.logger.error(f"Recovery failed for {component}: {recovery_error}")
            return False
    
    def get_component_status(self, component: str) -> Optional[ErrorContext]:
        """Get the current status of a component"""
        return self.error_contexts.get(component)
    
    def reset_component(self, component: str):
        """Reset error tracking for a component"""
        if component in self.error_contexts:
            context = self.error_contexts[component]
            context.error_count = 0
            context.recovery_attempts = 0
            context.last_error = None
            self.logger.info(f"Reset error tracking for {component}")
    
    def get_system_health(self) -> Dict[str, Any]:
        """Get overall system health status"""
        total_errors = sum(ctx.error_count for ctx in self.error_contexts.values())
        critical_components = [
            comp for comp, ctx in self.error_contexts.items()
            if ctx.severity == ErrorSeverity.CRITICAL and ctx.error_count > 0
        ]
        
        return {
            "total_components": len(self.error_contexts),
            "total_errors": total_errors,
            "critical_components": critical_components,
            "components_with_errors": [
                comp for comp, ctx in self.error_contexts.items()
                if ctx.error_count > 0
            ]
        }

# Global error boundary instance
error_boundary = ErrorBoundary()

def with_error_boundary(component: str, operation: str = "", 
                       severity: ErrorSeverity = ErrorSeverity.MEDIUM,
                       recovery_strategy: Optional[Callable] = None):
    """Decorator to wrap functions with error boundary"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                error_boundary.handle_error(component, operation or func.__name__, e, severity)
                raise
        return wrapper
    return decorator

def async_with_error_boundary(component: str, operation: str = "",
                             severity: ErrorSeverity = ErrorSeverity.MEDIUM,
                             recovery_strategy: Optional[Callable] = None):
    """Decorator to wrap async functions with error boundary"""
    def decorator(func):
        async def wrapper(*args, **kwargs):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                error_boundary.handle_error(component, operation or func.__name__, e, severity)
                raise
        return wrapper
    return decorator 