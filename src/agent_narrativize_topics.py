#!/usr/bin/env python3
# Om Shree Ganeshay Namah
# Agent: Narrativize topics -> Moodle-ready HTML pages (story + exercises + health + image placeholders)
# Usage:
#   export GEMINI_API_KEY="ya29...."
#   python src/agent_narrativize_topics.py \
#       --summary outputs/sample_final_summary.json \
#       --topics outputs/sample_moodle_topics.json \
#       --outdir outputs/topic_pages

import os
import re
import json
import argparse
from pathlib import Path
import logging
from typing import List, Dict, Any

import google.generativeai as genai
from google.generativeai import GenerativeModel
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

# ---------------------------
# Logging
# ---------------------------
logger = logging.getLogger("narrativize-agent")
logger.setLevel(logging.INFO)
handler = logging.StreamHandler()
handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
logger.addHandler(handler)

# ---------------------------
# Defaults
# ---------------------------
DEFAULT_MODEL = "gemini-2.5-flash"    # change to higher-tier if needed

# ---------------------------
# Helpers
# ---------------------------
def safe_filename(s: str) -> str:
    s = s.strip().lower()
    s = re.sub(r"[^\w\s-]", "", s)
    s = re.sub(r"\s+", "_", s)
    return s[:120]

def load_json(path: str) -> Dict[str, Any]:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Input file not found: {path}")
    return json.loads(p.read_text(encoding="utf8"))

IMAGE_PLACEHOLDER_RE = re.compile(r"<!--\s*IMAGE_PLACEHOLDER:\s*(.*?)\s*-->", re.IGNORECASE | re.DOTALL)

def extract_image_placeholders(html: str) -> List[str]:
    return [m.group(1).strip() for m in IMAGE_PLACEHOLDER_RE.finditer(html)]

# ---------------------------
# Prompt (carefully engineered)
# ---------------------------
# Note: We require the model to return ONLY Moodle-ready HTML.
TOPIC_PROMPT_TEMPLATE = """
You are a careful educational content writer and HTML formatter for Moodle (Page/Book).
Do NOT invent facts. Use ONLY the facts present in the supplied FINAL SUMMARY.
You MAY allow small, sensible variations in common food names (e.g., use 'carrot' or 'tomato' even if not explicitly listed, to create usable exercises),
but DO NOT invent new characters, new events, or a new storyline.

Task:
Given:
- TOPIC title: "{topic}"
- FULL_UNIT_SUMMARY: the authoritative content from the textbook (below)

Produce a single standalone, Moodle-ready HTML page that:
  1) Starts with an <h2> containing the topic title.
  2) If the topic includes or implies a story (e.g., "Mini visits the market"), RETELL that story in 2-4 short paragraphs as a child-friendly narrative. Do not invent new plot points; use only facts from the summary.
  3) If the topic mentions exercises (e.g., "fill-in-the-blank", "Yes/No"), produce actual short exercises (3–5 items) that a teacher can copy-paste:
       - For "fill-in-the-blank": produce 3 bullet <li> sentences with blanks like "The ____ is red."
       - For "Yes/No": produce 3 simple Yes/No items.
     Use only fruits/vegetables referenced in the summary or small sensible variations (as allowed).
  4) If the topic mentions health, values, or moral guidance (e.g., "eat vegetables every day"), produce a 3-4 line child-friendly explanation under a small <h3> "Why this matters" or similar.
  5) Where a picture would help a teacher, insert an image placeholder comment EXACTLY as:
       <!-- IMAGE_PLACEHOLDER: short description of desired image -->
     Example: <!-- IMAGE_PLACEHOLDER: "Mini and her father at a busy market stall with baskets of vegetables" -->
     These placeholders will be used by a later agent to fetch or embed images.
  6) Use only simple HTML tags: <h2>, <h3>, <p>, <ul>, <li>, <hr>, <figure>/<figcaption> optional. Do NOT include CSS or scripts.
  7) Keep the language concrete, vivid, and child-level. Avoid academic tone.
  8) Return ONLY the HTML. No JSON, no commentary, no extra markers.

FULL_UNIT_SUMMARY:
{final_summary}

TOPIC:
{topic}

Return the HTML now.
"""

# ---------------------------
# LLM call with retry
# ---------------------------
@retry(
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=1, min=1, max=20),
    retry=retry_if_exception_type(Exception)
)
def call_model_for_topic(prompt: str, model_name: str) -> str:
    logger.info("Calling LLM for topic...")
    model = GenerativeModel(model_name)
    resp = model.generate_content(prompt)
    # sdk returns resp.text in many cases
    text = getattr(resp, "text", None)
    if text is None:
        text = str(resp)
    return text.strip()

# ---------------------------
# Main generation
# ---------------------------
def generate_topic_pages(final_summary_path: str, topics_path: str, outdir: str, model_name: str, api_key_env: str):
    api_key = os.environ.get(api_key_env)
    if not api_key:
        logger.error(f"Missing API key. Set env {api_key_env}.")
        raise SystemExit(1)

    genai.configure(api_key=api_key)

    final_data = load_json(final_summary_path)
    topics_data = load_json(topics_path)

    if "final_summary" not in final_data:
        logger.error("final_summary.json must contain key 'final_summary'.")
        raise SystemExit(1)

    final_summary = final_data["final_summary"]
    topics = topics_data.get("topics") or []
    if not topics:
        logger.error("No topics found in topics.json. Expecting {'topics': [{'name': '...'}, ...]}")
        raise SystemExit(1)

    outdir_p = Path(outdir)
    outdir_p.mkdir(parents=True, exist_ok=True)

    index_entries: List[Dict[str, Any]] = []

    for idx, t in enumerate(topics, start=1):
        topic_name = t.get("name") if isinstance(t, dict) else str(t)
        logger.info(f"Processing topic {idx}: {topic_name}")

        prompt = TOPIC_PROMPT_TEMPLATE.format(topic=topic_name, final_summary=final_summary)
        try:
            html = call_model_for_topic(prompt, model_name)
        except Exception as e:
            logger.exception(f"LLM failed for topic {topic_name}")
            raise

        # Basic sanity: if model didn't return HTML, wrap it
        if not html.lstrip().startswith(("<h", "<p", "<div")):
            logger.warning("LLM output doesn't look like HTML. Wrapping into <div>.")
            html = "<div>\n" + html + "\n</div>"

        # Save HTML
        safe = safe_filename(topic_name)
        filename = f"{idx:02d}_{safe}.html"
        filepath = outdir_p / filename
        filepath.write_text(html, encoding="utf8")
        logger.info(f"Wrote page → {filepath}")

        # Extract image placeholders
        images = extract_image_placeholders(html)

        index_entries.append({
            "index": idx,
            "topic": topic_name,
            "file": filename,
            "image_placeholders": images
        })

    # Save index json
    index_path = outdir_p / "index.json"
    index_path.write_text(json.dumps(index_entries, indent=2, ensure_ascii=False), encoding="utf8")
    logger.info(f"Wrote index → {index_path}")

# ---------------------------
# CLI
# ---------------------------
def main():
    parser = argparse.ArgumentParser(description="Narrativize topics -> Moodle-ready HTML pages with image placeholders.")
    parser.add_argument("--summary", required=True, help="Path to final_summary.json")
    parser.add_argument("--topics", required=True, help="Path to topics.json")
    parser.add_argument("--outdir", default="outputs/topic_pages", help="Directory to write HTML pages")
    parser.add_argument("--model", default=DEFAULT_MODEL, help="Gemini model name")
    parser.add_argument("--api-key-env", default="GEMINI_API_KEY", help="Env var with API key")
    args = parser.parse_args()

    generate_topic_pages(args.summary, args.topics, args.outdir, args.model, args.api_key_env)

if __name__ == "__main__":
    main()
