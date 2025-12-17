#!/usr/bin/env python3
# Om Shree Ganeshay Namah
# Agent #2: Generate Moodle-ready HTML pages per topic.

import os
import json
import argparse
from pathlib import Path
import google.generativeai as genai
from google.generativeai import GenerativeModel
from tenacity import retry, stop_after_attempt, wait_exponential

# -----------------------------
# Retry Wrapper
# -----------------------------
@retry(
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=1, min=1, max=20)
)
def llm_call(model, prompt):
    resp = model.generate_content(prompt)
    return resp.text.strip()


# -----------------------------
# PROMPT FACTORY
# -----------------------------
def build_topic_prompt(topic, final_summary):
    return f"""

You are an educational content generator for Moodle.

Your task:
Given a TOPIC and the ORIGINAL FINAL SUMMARY, produce a Moodle-ready HTML page that EXPLAINS the topic exactly as it appears in the source text.

STRICT RULES:
- Do NOT expand the topic.
- Do NOT generalize or invent new activities.
- Do NOT add examples not present in the summary.
- You must RETELL or EXPLAIN the topic based only on the original document summary.
- If the topic includes a story (e.g., Mini visiting the market), you must TELL that story.
- The tone should be clear, simple, and teacher-friendly.
- Use <h2> for the title and <p> for explanation.
- Use <ul> only if necessary to clarify existing content.
- Everything MUST be grounded strictly in the source text.

Output:
Return ONLY Moodle-ready HTML (no commentary, no JSON).

TOPIC:
{topic}

FULL SUMMARY:
{final_summary}
"""


# -----------------------------
# MAIN SCRIPT
# -----------------------------
def main():
    parser = argparse.ArgumentParser(description="Generate Moodle HTML pages per topic.")
    parser.add_argument("--summary", required=True, help="Path to final_summary.json (after reduce).")
    parser.add_argument("--topics", required=True, help="Path to topics.json (structure from LLM).")
    parser.add_argument("--outdir", default="outputs/moodle_pages", help="Directory for HTML files.")
    parser.add_argument("--model", default="gemini-2.0-flash")
    parser.add_argument("--api-key-env", default="GEMINI_API_KEY")
    args = parser.parse_args()

    api_key = os.environ.get(args.api_key_env)
    if not api_key:
        print(f"Error: API key env {args.api_key_env} missing.")
        exit(1)

    # Load input files
    final_data = json.loads(Path(args.summary).read_text())
    topics_data = json.loads(Path(args.topics).read_text())

    final_summary = final_data["final_summary"]

    topics = [t["name"] for t in topics_data["topics"]]

    # Prepare output directory
    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    # Configure model
    genai.configure(api_key=api_key)
    model = GenerativeModel(args.model)

    print("\n=== Generating Moodle HTML Pages ===\n")

    index_list = []

    for idx, topic in enumerate(topics, start=1):
        prompt = build_topic_prompt(topic, final_summary)
        html = llm_call(model, prompt)

        # File naming
        safe_name = topic.lower().replace(" ", "_").replace("/", "_")
        filename = f"{idx:02d}_{safe_name}.html"
        filepath = outdir / filename

        filepath.write_text(html, encoding="utf8")
        print(f"Wrote → {filepath}")

        index_list.append({"topic": topic, "file": filename})

    # Save index
    (outdir / "index.json").write_text(json.dumps(index_list, indent=2))

    print("\nDONE! All topics generated.\nIndex saved to index.json.\n")


if __name__ == "__main__":
    main()
