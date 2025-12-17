#!/usr/bin/env python3
# Om Shree Ganeshay Namah
# Agent E — Moodle Course Importer (fixed parameter formatting)
#
# - Creates a course
# - Uploads images to Moodle draft via upload.php
# - Rewrites <img src="..."> to pluginfile draft URLs
# - Updates section summaries using core_course_update_sections
#
# Usage example (demo attach uses your uploaded PDF path from this session):
# python src/agent_e_moodle_importer_fixed.py \
#   --index outputs/topic_pages/index.json \
#   --pagedir outputs/topic_pages \
#   --moodle-url http://localhost \
#   --token 89fe2a8e6d82b68c57abb13410e4be61 \
#   --course-fullname "Grade 2 - Vegetables" \
#   --course-shortname "G2-VEG" \
#   --demo-attach /mnt/data/sample.pdf

import argparse
import json
import logging
import mimetypes
from pathlib import Path
from typing import List, Dict
import requests
import re

LOG = logging.getLogger("AgentE")
LOG.setLevel(logging.INFO)
LOG.addHandler(logging.StreamHandler())

IMG_SRC_RE = re.compile(r'<img[^>]+src=(?P<q>["\'])(?P<src>.*?)(?P=q)', flags=re.IGNORECASE)

def post_rest(base_url: str, wsfunction: str, token: str, params: Dict[str, str]):
    """
    POST to Moodle REST server with already-assembled params dict.
    This function expects params to be flat and in Moodle PHP array format
    (e.g. courses[0][fullname]=..., sections[0][summary]=...).
    """
    url = base_url.rstrip("/") + "/webservice/rest/server.php"
    payload = {"wstoken": token, "moodlewsrestformat": "json", "wsfunction": wsfunction}
    payload.update(params)
    LOG.debug("POST %s -> %s keys=%s", wsfunction, url, list(params.keys())[:6])
    r = requests.post(url, data=payload, timeout=60)
    try:
        r.raise_for_status()
    except Exception as e:
        LOG.error("HTTP error: %s\nResponse text:\n%s", e, r.text[:800])
        raise

    try:
        j = r.json()
    except Exception:
        LOG.error("Non-JSON response from Moodle (first 800 chars):\n%s", r.text[:800])
        raise

    if isinstance(j, dict) and j.get("exception"):
        LOG.error("Moodle returned exception: %s", j)
        raise RuntimeError(f"Moodle WS error: {j}")
    return j

def upload_file_to_draft(base_url: str, token: str, filepath: Path):
    """
    Upload a file via /webservice/upload.php -> returns draft item id.
    """
    filepath = Path(filepath)
    if not filepath.exists():
        raise FileNotFoundError(filepath)
    url = base_url.rstrip("/") + "/webservice/upload.php"
    files = {
        "file": (filepath.name, filepath.read_bytes(), mimetypes.guess_type(str(filepath))[0] or "application/octet-stream")
    }
    params = {"token": token}
    LOG.info("Uploading file to upload.php: %s", filepath.name)
    r = requests.post(url, data=params, files=files, timeout=120)
    try:
        r.raise_for_status()
    except Exception:
        LOG.error("Upload failed HTTP %s: %s", r.status_code, r.text[:800])
        raise

    try:
        j = r.json()
    except Exception:
        LOG.error("Non-JSON upload.php response:\n%s", r.text[:800])
        raise

    # typical response shape: [{"itemid": 12345, "filename": "x.png", ...}]
    if isinstance(j, list) and j and "itemid" in j[0]:
        LOG.debug("upload.php response: %s", j[0])
        return int(j[0]["itemid"])
    # some configs may return {"itemid":123}
    if isinstance(j, dict) and "itemid" in j:
        return int(j["itemid"])
    LOG.error("Could not parse upload response: %s", j)
    raise RuntimeError("Unexpected upload.php response")

def find_local_images(html_text: str, pagedir: Path) -> List[Path]:
    imgs = []
    for m in IMG_SRC_RE.finditer(html_text):
        src = m.group("src")
        if src.startswith("http://") or src.startswith("https://") or src.startswith("data:"):
            continue
        p = (pagedir / src).resolve()
        if p.exists():
            imgs.append(p)
    # dedupe while preserving order
    seen = set()
    out = []
    for p in imgs:
        if str(p) not in seen:
            out.append(p)
            seen.add(str(p))
    return out

def rewrite_to_draft_urls(html_text: str, uploaded_map: Dict[str,int], base_url: str, userid_for_pluginfile: int = 0):
    """
    Replace local relative srcs with pluginfile draft URLs.
    We produce: {base}/pluginfile.php/{userid}/user/draft/{draftitemid}/{filename}
    If userid_for_pluginfile is 0, we use 0 (works on many installs).
    """
    def repl(m):
        src = m.group("src")
        for name, itemid in uploaded_map.items():
            if src.endswith(name):
                filename = Path(name).name
                # pluginfile path:
                return f'src="{base_url.rstrip("/")}/pluginfile.php/{userid_for_pluginfile}/user/draft/{itemid}/{filename}"'
        return m.group(0)
    # --- PATTERN ---
    pattern = r'\.png"\/>'
    replacement = r'.png"'
    html = IMG_SRC_RE.sub(repl, html_text)
    print (f"Before html re {html}"
    return re.sub(pattern, replacement, html)
    print (f"after html re {html}"

def create_course(base_url: str, token: str, fullname: str, shortname: str, categoryid: int = 1):
    """
    Use proper Moodle array param format: courses[0][fullname], courses[0][shortname], ...
    """
    params = {
        "courses[0][fullname]": fullname,
        "courses[0][shortname]": shortname,
        "courses[0][categoryid]": str(categoryid),
        "courses[0][visible]": "1"
    }
    result = post_rest(base_url, "core_course_create_courses", token, params)
    # expected list with first element having 'id'
    if isinstance(result, list) and result and "id" in result[0]:
        return int(result[0]["id"])
    LOG.error("Unexpected create_courses response: %s", result)
    raise RuntimeError("course creation failed")

def update_section_summary(base_url: str, token: str, courseid: int, sectionnum: int, html_summary: str):
    """
    Moodle expects sections[] in this form:
      sections[0][id]  -> section id (section number)
      sections[0][courseid]
      sections[0][summary]
      sections[0][summaryformat]
    We'll map sectionnum -> id (Moodle topics start at 1).
    """
    params = {
        f"sections[0][id]": str(sectionnum),
        f"sections[0][courseid]": str(courseid),
        f"sections[0][summary]": html_summary,
        f"sections[0][summaryformat]": "1"
    }
#    return post_rest(base_url, "core_course_update_sections", token, params)
    return post_rest(base_url, "core_course_edit_section", token, params)

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--index", required=True)
    p.add_argument("--pagedir", required=True)
    p.add_argument("--moodle-url", required=True)
    p.add_argument("--token", required=True)
    p.add_argument("--course-fullname", required=True)
    p.add_argument("--course-shortname", required=True)
    p.add_argument("--category", default=1, type=int)
    p.add_argument("--userid", default=0, type=int, help="userid to use in pluginfile URLs (0 is generic)")
    p.add_argument("--demo-attach", default=None, help="optional file to upload as course demo attachment")
    args = p.parse_args()

    base = args.moodle_url.rstrip("/")
    token = args.token
    pagedir = Path(args.pagedir)

    LOG.info("Agent E (fixed) starting import...")
    LOG.info("Creating course: %s / %s", args.course_fullname, args.course_shortname)
    courseid = create_course(base, token, args.course_fullname, args.course_shortname, args.category)
    LOG.info("Created course id=%s", courseid)

    # load index
    idx = json.loads(Path(args.index).read_text(encoding="utf8"))

    # for each index entry create section content
    for idx_num, entry in enumerate(idx, start=1):
        # expect file names like "01_interactive_learning_approaches.html"
        filebase = Path(entry["file"]).stem
        html_in = pagedir / (filebase + "_with_images.html")
        if not html_in.exists():
            LOG.warning("Missing generated page: %s, skipping", html_in)
            continue
        LOG.info("Processing section %d -> %s", idx_num, html_in.name)
        html_text = html_in.read_text(encoding="utf8")

        # find local images in HTML and upload each via upload.php
        local_images = find_local_images(html_text, pagedir)
        LOG.info("Found %d local image(s) for upload", len(local_images))
        uploaded_map = {}
        for img_path in local_images:
            try:
                draft_itemid = upload_file_to_draft(base, token, img_path)
                uploaded_map[img_path.name] = draft_itemid
                LOG.info("Uploaded %s -> draft %s", img_path.name, draft_itemid)
            except Exception as e:
                LOG.exception("Upload failed for %s: %s", img_path, e)

        # rewrite HTML to pluginfile draft URLs
        new_html = rewrite_to_draft_urls(html_text, uploaded_map, base, userid_for_pluginfile=args.userid)

        # update section summary
        try:
            update_section_summary(base, token, courseid, idx_num, new_html)
            LOG.info("Updated section %d summary", idx_num)
        except Exception as e:
            LOG.exception("Failed to update section %d: %s", idx_num, e)

    # optionally upload demo attach (example: /mnt/data/sample.pdf)
    if args.demo_attach:
        demo_path = Path(args.demo_attach)
        if demo_path.exists():
            try:
                did = upload_file_to_draft(base, token, demo_path)
                LOG.info("Uploaded demo attach %s -> draft %s", demo_path.name, did)
            except Exception as e:
                LOG.exception("Demo attach upload failed: %s", e)

    LOG.info("Agent E (fixed) DONE.")

if __name__ == "__main__":
    main()
