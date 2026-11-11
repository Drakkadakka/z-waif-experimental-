#!/usr/bin/env python3
"""
Export chat_learner.db into an instruction-tuning JSONL dataset.

Each record will contain: {"instruction", "input", "output"}
"""
import sqlite3
import json
import argparse
from pathlib import Path


def export_dataset(db_path: str, out_path: str):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    # Join messages and emotional states for richer labels
    cur.execute(
        """
        SELECT m.id, m.message, m.sentiment, m.timestamp, m.user_id, COALESCE(e.emotion, '') as emotion
        FROM messages m
        LEFT JOIN emotional_states e ON e.message_id = m.id
        ORDER BY m.id ASC
        """
    )

    rows = cur.fetchall()
    conn.close()

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, 'w', encoding='utf-8') as out:
        for _, message, sentiment, ts, user_id, emotion in rows:
            record = {
                "instruction": "Given the user's message and optional sentiment/emotion, write an empathetic helpful assistant reply.",
                "input": json.dumps({
                    "message": message,
                    "sentiment": sentiment,
                    "emotion": emotion,
                    "user_id": user_id,
                    "timestamp": ts
                }, ensure_ascii=False),
                "output": ""
            }
            out.write(json.dumps(record, ensure_ascii=False) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', default='chat_learner.db')
    ap.add_argument('--out', default='datasets/personal_dataset.jsonl')
    args = ap.parse_args()

    export_dataset(args.db, args.out)
    print(f"Exported dataset to {args.out}")


if __name__ == '__main__':
    main()


