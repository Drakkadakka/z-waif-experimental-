import json
import yaml
import os
from pathlib import Path
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Global character card variables
character_card = "No character card loaded!"
visual_character_card = "No character card loaded!"

def load_char_card():
    """Load character card from YAML files"""
    global character_card
    global visual_character_card

    try:
        # Resolve default/base directory, optionally via environment
        base_dir = os.environ.get("ZW_CONFIGURABLES_DIR")
        if base_dir:
            char_card_path = Path(os.path.join(base_dir, "CharacterCard.yaml"))
            visual_char_card_path = Path(os.path.join(base_dir, "CharacterCardVisual.yaml"))
        else:
            char_card_path = Path("Configurables/CharacterCard.yaml")
            visual_char_card_path = Path("Configurables/CharacterCardVisual.yaml")

        # Environment overrides for explicit file paths
        env_char_path = os.environ.get("ZW_CHARACTER_CARD_PATH")
        if env_char_path:
            try:
                resolved = Path(os.path.expanduser(env_char_path)).resolve()
                if resolved.exists():
                    char_card_path = resolved
            except Exception:
                pass

        env_visual_char_path = os.environ.get("ZW_VISUAL_CHARACTER_CARD_PATH")
        if env_visual_char_path:
            try:
                resolved_v = Path(os.path.expanduser(env_visual_char_path)).resolve()
                if resolved_v.exists():
                    visual_char_card_path = resolved_v
            except Exception:
                pass

        # Try to load main character card (YAML or JSON)
        if char_card_path.exists():
            if char_card_path.suffix.lower() == ".json":
                with open(char_card_path, 'r', encoding='utf-8') as infile:
                    try:
                        character_card_loader = json.load(infile)
                    except Exception as e:
                        logging.error(f"Error parsing character card JSON: {e}")
                        character_card_loader = {}
            else:
                with open(char_card_path, 'r', encoding='utf-8') as infile:
                    character_card_loader = yaml.load(infile, Loader=yaml.FullLoader)
            character_card = (character_card_loader or {}).get("Character Card", "No character card found!")
            logging.info("Loaded character card successfully")
        else:
            # Fallback: try JSON default path if YAML missing
            char_card_json_path = Path(os.path.join(base_dir, "CharacterCard.json")) if base_dir else Path("Configurables/CharacterCard.json")
            if char_card_json_path.exists():
                try:
                    with open(char_card_json_path, 'r', encoding='utf-8') as infile:
                        character_card_loader = json.load(infile)
                        character_card = character_card_loader.get("Character Card", "No character card found!")
                        logging.info("Loaded character card (JSON) successfully")
                except Exception as e:
                    logging.error(f"Error parsing fallback character card JSON: {e}")
                    character_card = "Error: Invalid character card format"
            else:
                logging.warning("Character card not found; using default")
                character_card = "Default character card - please configure CharacterCard.yaml or CharacterCard.json"

        # Try to load visual character card (YAML or JSON)
        if visual_char_card_path.exists():
            if visual_char_card_path.suffix.lower() == ".json":
                with open(visual_char_card_path, 'r', encoding='utf-8') as infile:
                    try:
                        visual_character_card_loader = json.load(infile)
                    except Exception as e:
                        logging.error(f"Error parsing visual character card JSON: {e}")
                        visual_character_card_loader = {}
            else:
                with open(visual_char_card_path, 'r', encoding='utf-8') as infile:
                    visual_character_card_loader = yaml.load(infile, Loader=yaml.FullLoader)
            visual_character_card = (visual_character_card_loader or {}).get("Character Card Visual", character_card)
            logging.info("Loaded visual character card successfully")
        else:
            # Fallback: try JSON default path if YAML missing
            visual_char_card_json_path = Path(os.path.join(base_dir, "CharacterCardVisual.json")) if base_dir else Path("Configurables/CharacterCardVisual.json")
            if visual_char_card_json_path.exists():
                try:
                    with open(visual_char_card_json_path, 'r', encoding='utf-8') as infile:
                        visual_character_card_loader = json.load(infile)
                        visual_character_card = visual_character_card_loader.get("Character Card Visual", character_card)
                        logging.info("Loaded visual character card (JSON) successfully")
                except Exception as e:
                    logging.error(f"Error parsing fallback visual character card JSON: {e}")
                    visual_character_card = character_card
            else:
                logging.info("No visual character card found - using main character card")
                visual_character_card = character_card

    except FileNotFoundError as e:
        logging.error(f"Character card file not found: {e}")
        character_card = "Error: Character card file not found"
        visual_character_card = character_card
    except yaml.YAMLError as e:
        logging.error(f"Error parsing character card YAML: {e}")
        character_card = "Error: Invalid character card format"
        visual_character_card = character_card
    except Exception as e:
        logging.error(f"Unexpected error loading character card: {e}")
        character_card = "Error: Unable to load character card"
        visual_character_card = character_card

def get_character_card():
    """Get the main character card content"""
    return character_card

def get_visual_character_card():
    """Get the visual character card content"""
    return visual_character_card

def reload_character_cards():
    """Reload character cards from files"""
    load_char_card()

# Load character cards on module import
load_char_card()
