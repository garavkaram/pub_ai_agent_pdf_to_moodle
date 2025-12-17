#!/usr/bin/env python3
# phase2_reduce.py
# Om Shree Ganeshay Namah

import json
import argparse
from pathlib import Path
import google.generativeai as genai
from google.generativeai import GenerativeModel


def reduce_summary(summaries, model):
    text = "\n".join(summaries)
    
    prompt = f"""
You are an expert analyst.

Combine the following bullet summaries from a document into a single,
concise high-level summary (10–12 bullet points).

Avoid repetition. Merge overlapping points. Keep only essential ideas.

TEXT:
{text}
"""
    resp = model.generate_content(prompt)
    return resp.text.strip()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--api-key", required=True)
    args = parser.parse_args()

    # Load summaries
    data = json.loads(Path(args.input).read_text())
    summaries = [c["summary"] for c in data["chunk_summaries"]]

    # Configure Gemini API
    genai.configure(api_key=args.api_key)

    # Create model instance
    model = GenerativeModel("gemini-2.0-flash")   # or gemini-2.0-pro if needed

    # Generate reduced summary
    final_summary = reduce_summary(summaries, model)

    # Save
    out = {
        "meta": data["meta"],
        "final_summary": final_summary
    }
    Path(args.out).write_text(json.dumps(out, indent=2))
    print("Saved final summary →", args.out)


if __name__ == "__main__":
    main()
