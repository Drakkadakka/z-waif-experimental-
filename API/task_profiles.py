import yaml
import os
from pathlib import Path
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Global task profiles list
task_profiles = []

def load_task_profiles():
    """Load task profiles from YAML files in Configurables/TaskProfiles directory"""
    global task_profiles

    # Clear existing profiles
    task_profiles = []

    # Determine TaskProfiles directory (env-overridable)
    base_dir = os.environ.get("ZW_CONFIGURABLES_DIR")
    custom_dir = os.environ.get("ZW_TASK_PROFILES_DIR")
    if custom_dir:
        task_profiles_dir = Path(custom_dir)
    elif base_dir:
        task_profiles_dir = Path(base_dir) / "TaskProfiles"
    else:
        task_profiles_dir = Path("Configurables/TaskProfiles")
    if not task_profiles_dir.exists():
        logging.info("TaskProfiles directory not found - creating it")
        task_profiles_dir.mkdir(parents=True, exist_ok=True)
        return

    try:
        # Load all YAML (and YML) files from the TaskProfiles directory
        for file_path in list(task_profiles_dir.glob("*.yaml")) + list(task_profiles_dir.glob("*.yml")):
            try:
                with open(file_path, 'r', encoding='utf-8') as infile:
                    task_loader = yaml.load(infile, Loader=yaml.FullLoader)

                    if task_loader and "Task" in task_loader and "Description" in task_loader:
                        # Append as [task_name, description]
                        task_profiles.append([
                            task_loader["Task"],
                            task_loader["Description"]
                        ])
                        logging.info(f"Loaded task profile: {task_loader['Task']}")
                    else:
                        logging.warning(f"Invalid task profile format in {file_path}")

            except yaml.YAMLError as e:
                logging.error(f"Error parsing task profile {file_path}: {e}")
            except Exception as e:
                logging.error(f"Error loading task profile {file_path}: {e}")

        logging.info(f"Loaded {len(task_profiles)} task profiles")

    except Exception as e:
        logging.error(f"Error loading task profiles: {e}")

def get_task_profiles():
    """Get the list of available task profiles"""
    return task_profiles

def get_task_profile(task_name):
    """Get a specific task profile by name"""
    for task_profile in task_profiles:
        if task_profile[0] == task_name:
            return task_profile
    return None

def reload_task_profiles():
    """Reload task profiles from files"""
    load_task_profiles()

# Load task profiles on module import
load_task_profiles()
