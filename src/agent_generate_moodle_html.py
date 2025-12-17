#!/usr/bin/env python3
# Om Shree Ganeshay Namah
# Enhanced Agent: Generate Moodle-ready HTML + topics.json
# Input: final_summary.json OR chunk_summaries.json
# Output: HTML + auto extracted topics.json

import os
import re
import json
import argparse
import logging
from pathlib import Path

import google.generativeai as genai
from google.generativeai import GenerativeModel

from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

# --------------------------------------
# LOGGING
# --------------------------------------
logger = logging.getLogger("moodle-agent")
logger.setLevel(logging.INFO)
handler = logging.StreamHandler()
handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
logger.addHandler(handler)

DEFAULT_MODEL = "gemini-2.5-flash"


# --------------------------------------
# UTIL FUNCTIONS
# --------------------------------------

def load_json(path: str):
    return json.loads(Path(path).read_text())

def detect_input_type(data):
    if "final_summary" in data:
        return "final_summary"
    if "chunk_summaries" in data:
        return "chunk_summaries"
    if "chunks" in data:
        return "chunks"
    return "unknown"


def build_prompt_from_final_summary(final_summary: str, max_sections: int = 12):
    """Your existing prompt — unchanged."""
    return f"""
You are an expert instructional designer and HTML generator specialized for Moodle.

Task:
Generate clean Moodle-ready HTML containing:
 - 2–3 sentence module intro
 - <h3> sections, one per major topic
 - One paragraph per topic
 - <hr> between topics
 - No CSS, no JS, no external links
 - Maximum {max_sections} sections

Return ONLY HTML.

FINAL SUMMARY:
{final_summary}
"""


def build_prompt_from_chunk_summaries(chunk_summaries, max_sections=12):
    combined = "\n".join([c["summary"] for c in chunk_summaries])
    return f"""
You are an expert instructional designer and HTML generator for Moodle.

Task:
Convert the following chunk summaries into a structured HTML module:
 - Intro paragraph (2–3 sentences)
 - <h3> sections
 - One paragraph per section
 - <hr> separators
 - No CSS/JS

Max sections: {max_sections}

DATA:
{combined}

Return ONLY HTML.
"""


# --------------------------------------
# LLM CALL WITH RETRY
# --------------------------------------
@retry(
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=1, min=1, max=20),
    retry=retry_if_exception_type(Exception)
)
def call_model(prompt: str, model_name: str):
    logger.info("Calling model...")
    model = GenerativeModel(model_name)
    res = model.generate_content(prompt)
    return res.text.strip()


# --------------------------------------
# TOPIC EXTRACTION
# --------------------------------------
def extract_topics_from_html(html: str):
    """
    Extract <h3>Topic Title</h3> headings.
    Returns list of topic names.
    """
    headings = re.findall(r"<h3[^>]*>(.*?)</h3>", html, flags=re.IGNORECASE | re.DOTALL)
    topics = [re.sub(r"\s+", " ", h).strip() for h in headings]
    return topics


def save_topics_json(topics, out_path: str):
    data = {
        "topics": [
            {"index": i+1, "name": t}
            for i, t in enumerate(topics)
        ]
    }
    Path(out_path).write_text(json.dumps(data, indent=2))
    logger.info(f"Saved topics JSON → {out_path}")


# --------------------------------------
# MAIN
# --------------------------------------
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--topics-out", default=None,
                        help="Where to write auto-generated topics.json")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--api-key-env", default="GEMINI_API_KEY")
    args = parser.parse_args()

    # API Key
    api_key = os.environ.get(args.api_key_env)
    if not api_key:
        logger.error(f"Missing env {args.api_key_env}")
        raise SystemExit(1)

    genai.configure(api_key=api_key)

    # Load input
    data = load_json(args.input)
    input_type = detect_input_type(data)
    logger.info(f"Detected input type: {input_type}")

    if input_type == "final_summary":
        prompt = build_prompt_from_final_summary(data["final_summary"])
    elif input_type == "chunk_summaries":
        prompt = build_prompt_from_chunk_summaries(data["chunk_summaries"])
    elif input_type == "chunks":
        combined = "\n".join([c["text"] for c in data["chunks"]])
        prompt = build_prompt_from_final_summary(combined)
    else:
        logger.error("Unsupported input format.")
        raise SystemExit(1)

    # LLM
    html = call_model(prompt, args.model)

    # Save HTML
    Path(args.out).write_text(html, encoding="utf8")
    logger.info(f"Wrote HTML → {args.out}")

    # Extract topics & save topics.json
    topics = extract_topics_from_html(html)
    if not topics:
        logger.warning("⚠ No <h3> headings found—cannot generate topics.json")
    else:
        topics_json_path = args.topics_out or (str(Path(args.out).with_suffix("")) + "_topics.json")
        save_topics_json(topics, topics_json_path)

    logger.info("Agent finished successfully.")


if __name__ == "__main__":
    main()
