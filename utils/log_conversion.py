import json
import os
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

converted_log_count = 0

# For importing SillyTavern chats converted to Character.AI JSONL format
def run_conversion():
    logging.info("Running log conversion.")
    global converted_log_count

    drop_dir = os.path.join("Logs", "Drop_Converts_Here")
    if not os.path.isdir(drop_dir):
        return

    for file in os.listdir(drop_dir):
        if file.endswith(".jsonl"):
            path = os.path.join(drop_dir, file)
            try:
                with open(path, encoding="utf8") as f:
                    data = [json.loads(line) for line in f]
            except Exception as e:
                logging.error(f"Failed to read {path}: {e}")
                continue

            # Convert to Z-Waif history format [[user, assistant], ...]
            i = 1  # first line often header; skip
            temp_log = [["[System L] Start of New Log!", ""]]
            last_sender = "None"
            temp_pair = ["", ""]

            while i < len(data):
                name = data[i].get("name", "")
                mes = data[i].get("mes", "")

                if name == "You":
                    if last_sender == "You":
                        temp_log.append(temp_pair)
                        temp_pair = ["", ""]
                    temp_pair[0] = mes
                    last_sender = name
                else:
                    temp_pair[1] = mes
                    last_sender = name
                    temp_log.append(temp_pair)
                    temp_pair = ["", ""]
                i += 1

            converted_log_count += 1
            out_path = os.path.join("Logs", f"ChatLog-Converted-{converted_log_count}.json")
            try:
                with open(out_path, 'w', encoding="utf8") as outfile:
                    json.dump(temp_log, outfile, indent=4, ensure_ascii=False)
                logging.info(f"Converted {file} -> {out_path}")
            except Exception as e:
                logging.error(f"Failed to write {out_path}: {e}")
