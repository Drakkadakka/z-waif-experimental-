import psutil
import logging
from dataclasses import dataclass
from typing import Dict, Optional
import threading
import json
from pathlib import Path
import time

@dataclass
class ResourceStats:
    cpu_percent: float
    memory_percent: float
    timestamp: float

class ResourceMonitor:
    def __init__(self):
        self.stats_history: Dict[str, list[ResourceStats]] = {}
        self.warning_thresholds = {
            'cpu': 80.0,
            'memory': 80.0
        }
        self._threads: Dict[str, threading.Thread] = {}

    async def monitor_resources(self, component_name: str) -> ResourceStats:
        stats = ResourceStats(
            cpu_percent=psutil.cpu_percent(),
            memory_percent=psutil.virtual_memory().percent,
            timestamp=time.time()
        )
        
        if component_name not in self.stats_history:
            self.stats_history[component_name] = []
        
        self.stats_history[component_name].append(stats)
        
        # Check thresholds
        if stats.cpu_percent > self.warning_thresholds['cpu']:
            logging.warning(f"High CPU usage ({stats.cpu_percent}%) in {component_name}")
        if stats.memory_percent > self.warning_thresholds['memory']:
            logging.warning(f"High memory usage ({stats.memory_percent}%) in {component_name}")
            
        return stats 

    def get_last_stats(self, component_name: str) -> Optional[ResourceStats]:
        """Return the most recent stats for a component, or None if unavailable."""
        history = self.stats_history.get(component_name)
        if not history:
            return None
        return history[-1]

    # --- Integration helpers ---
    def set_thresholds(self, cpu: Optional[float] = None, memory: Optional[float] = None) -> None:
        if isinstance(cpu, (int, float)):
            self.warning_thresholds['cpu'] = float(cpu)
        if isinstance(memory, (int, float)):
            self.warning_thresholds['memory'] = float(memory)

    def start_background_monitoring(self, component_name: str, interval: float = 5.0) -> None:
        """Start a background thread that periodically records resource stats."""
        if component_name in self._threads and self._threads[component_name].is_alive():
            return

        def _loop():
            while True:
                try:
                    # Use sync variant to avoid managing event loops here
                    stats = ResourceStats(
                        cpu_percent=psutil.cpu_percent(),
                        memory_percent=psutil.virtual_memory().percent,
                        timestamp=time.time()
                    )
                    if component_name not in self.stats_history:
                        self.stats_history[component_name] = []
                    self.stats_history[component_name].append(stats)
                    if stats.cpu_percent > self.warning_thresholds['cpu']:
                        logging.warning(f"High CPU usage ({stats.cpu_percent}%) in {component_name}")
                    if stats.memory_percent > self.warning_thresholds['memory']:
                        logging.warning(f"High memory usage ({stats.memory_percent}%) in {component_name}")
                except Exception as _e:
                    pass
                time.sleep(max(0.5, float(interval)))

        t = threading.Thread(target=_loop, daemon=True)
        self._threads[component_name] = t
        t.start()

    def export_history(self, path: str = 'performance_history.json') -> bool:
        """Export gathered stats history to JSON for dashboards/tools."""
        try:
            serializable = {
                name: [
                    {
                        'cpu': s.cpu_percent,
                        'memory': s.memory_percent,
                        'timestamp': s.timestamp,
                    } for s in samples
                ] for name, samples in self.stats_history.items()
            }
            Path(path).write_text(json.dumps(serializable, indent=2), encoding='utf-8')
            return True
        except Exception as _e:
            return False