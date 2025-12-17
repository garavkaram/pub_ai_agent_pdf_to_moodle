#!/usr/bin/env python3
# phase2_summarize_chunks.py
# Om Shree Ganeshay Namah

import json
import argparse
from pathlib import Path
import google.generativeai as genai
from google.generativeai import GenerativeModel

def summarize_chunk(text, model):
    prompt = f"""
You are an expert document summarizer.
Summarize the following chunk of text in 5–7 bullet points.
Return ONLY the bullet points.

TEXT:
{text}
"""
    response = model.generate_content(prompt)
    return response.text.strip()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--api-key", required=True)
    args = parser.parse_args()

    # Gemini config
    genai.configure(api_key=args.api_key)
    model = GenerativeModel("models/gemini-2.5-flash")

    # Load chunks
    data = json.loads(Path(args.input).read_text())
    chunks = data["chunks"]

    summaries = []

    for item in chunks:
        ch_id = item["id"]
        text = item["text"]
        print(f"Summarizing chunk {ch_id}...")
        summary = summarize_chunk(text, model)
        summaries.append({"id": ch_id, "summary": summary})

    out = {
        "meta": data["meta"],
        "chunk_summaries": summaries
    }

    Path(args.out).write_text(json.dumps(out, indent=2))
    print(f"Saved summaries → {args.out}")

if __name__ == "__main__":
    main()
