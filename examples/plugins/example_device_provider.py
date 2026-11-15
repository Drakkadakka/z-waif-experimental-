"""Example smart-home device provider.

Run from the repo root:  python examples/plugins/example_device_provider.py

Registers a fake "coffee machine" provider and applies it via a scene.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from utils.smart_home import BaseProvider, DeviceResult, get_smart_home


class CoffeeMachineProvider(BaseProvider):
    name = "coffee"

    def available(self) -> bool:
        return True

    def execute(self, device: str, action: str, params: dict) -> DeviceResult:
        if action in ("brew", "on"):
            return DeviceResult(True, self.name, action, device, "brewing a fresh cup")
        if action == "off":
            return DeviceResult(True, self.name, action, device, "coffee machine off")
        return DeviceResult(False, self.name, action, device, "unsupported action")


def main() -> None:
    manager = get_smart_home()
    manager.providers["coffee"] = CoffeeMachineProvider()
    result = manager.execute_action({"provider": "coffee", "device": "kitchen", "action": "brew", "params": {}})
    print("Result:", result.summary())
    print("Providers:", ", ".join(manager.available_providers()))


if __name__ == "__main__":
    main()
