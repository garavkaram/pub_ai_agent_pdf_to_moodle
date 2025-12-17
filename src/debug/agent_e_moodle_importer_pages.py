#!/usr/bin/env python3
# Om Shree Ganeshay Namah
# Agent E — Moodle Importer (Page activity mode)
#
# Creates one Moodle Page activity per topic, uploads images, and injects HTML.
#
# Usage:
#   export GEMINI_API_KEY=...   # not needed for this script, just leftover from pipeline
#   python src/agent_e_moodle_importer_pages.py \
#     --index outputs/topic_pages/index.json \
#     --pagedir outputs/topic_pages \
#     --moodle-url http://localhost \
#     --token YOURTOKEN \
#     --course-fullname "Grade 2 - Vegetables" \
#     --course-shortname "G2-VEG"
#
# Optional:
#   --userid 0     # userid used in pluginfile URLs (default 0)
#   --demo-attach /mnt/data/sample.pdf

import argparse
import json
import logging
import mimetypes
import re
from pathlib import Path
from typing import Dict, List
import requests

# Logging
LOG = logging.getLogger("AgentE-pages")
LOG.setLevel(logging.INFO)
LOG.addHandler(logging.StreamHandler())

IMG_SRC_RE = re.compile(r'<img[^>]+src=(?P<q>["\'])(?P<src>.*?)(?P=q)', flags=re.IGNORECASE)

def post_rest(base_url: str, wsfunction: str, token: str, params: Dict[str,str]):
    url = base_url.rstrip("/") + "/webservice/rest/server.php"
    payload = {"wstoken": token, "moodlewsrestformat": "json", "wsfunction": wsfunction}
    payload.update(params)
    LOG.debug("POST %s -> %s (params keys: %s)", wsfunction, url, list(params.keys())[:8])
    r = requests.post(url, data=payload, timeout=60)
    try:
        r.raise_for_status()
    except Exception as e:
        LOG.error("HTTP error calling %s: %s\nResponse first 1000 chars:\n%s", wsfunction, e, r.text[:1000])
        raise
    try:
        j = r.json()
    except Exception:
        LOG.error("Non-JSON response from Moodle (first 1000 chars):\n%s", r.text[:1000])
        raise
    # Moodle returns a dict with 'exception' if error
    if isinstance(j, dict) and j.get("exception"):
        LOG.error("Moodle WS returned exception: %s", j)
        raise RuntimeError(j)
    return j

def upload_file_to_draft(base_url: str, token: str, filepath: Path) -> int:
    url = base_url.rstrip("/") + "/webservice/upload.php"
    if not filepath.exists():
        raise FileNotFoundError(filepath)
    mimetype = mimetypes.guess_type(str(filepath))[0] or "application/octet-stream"
    files = {"file": (filepath.name, filepath.read_bytes(), mimetype)}
    params = {"token": token}
    LOG.info("Uploading %s -> upload.php", filepath.name)
    r = requests.post(url, data=params, files=files, timeout=120)
    try:
        r.raise_for_status()
    except Exception:
        LOG.error("Upload HTTP error: %s\nResponse:\n%s", r.status_code, r.text[:1000])
        raise
    try:
        j = r.json()
    except Exception:
        LOG.error("upload.php returned non-json response:\n%s", r.text[:1000])
        raise
    # Typical shape: [{"itemid":12345, "filename":"..."}]
    if isinstance(j, list) and j and "itemid" in j[0]:
        return int(j[0]["itemid"])
    if isinstance(j, dict) and "itemid" in j:
        return int(j["itemid"])
    LOG.error("Unexpected upload.php response: %s", j)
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
    # dedupe preserving order
    seen = set()
    out = []
    for p in imgs:
        if str(p) not in seen:
            out.append(p)
            seen.add(str(p))
    return out

def rewrite_images_to_pluginfile(html_text: str, uploaded_map: Dict[str,int], base_url: str, userid: int = 0):
    """
    Replace images referencing local files with pluginfile.php user/draft URLs:
      <img src="images/foo.png"> -> <img src="https://moodle/pluginfile.php/0/user/draft/<itemid>/foo.png">
    """
    def repl(m):
        src = m.group("src")
        for name, itemid in uploaded_map.items():
            if src.endswith(name):
                filename = Path(name).name
                return f'src="{base_url.rstrip("/")}/pluginfile.php/{userid}/user/draft/{itemid}/{filename}"'
        return m.group(0)
    return IMG_SRC_RE.sub(repl, html_text)

def create_course(base_url: str, token: str, fullname: str, shortname: str, categoryid: int = 1) -> int:
    params = {
        "courses[0][fullname]": fullname,
        "courses[0][shortname]": shortname,
        "courses[0][categoryid]": str(categoryid),
        "courses[0][visible]": "1"
    }
    res = post_rest(base_url, "core_course_create_courses", token, params)
    if isinstance(res, list) and res and "id" in res[0]:
        return int(res[0]["id"])
    LOG.error("Unexpected core_course_create_courses response: %s", res)
    raise RuntimeError("course creation failed")

def create_page_module(base_url, token, courseid, section, title, html, draftid=0):
    params = {
        "courseid": courseid,
        "section": section,
        "title": title,
        "html": html,
        "draftitemid": draftid,
        "visible": 1,
        "intro": title,
        "introformat": 1
    }
    return post_rest(base_url, "local_vgenws_create_page_with_files", token, params)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--index", required=True, help="index.json path")
    parser.add_argument("--pagedir", required=True, help="dir with *_with_images.html and images/")
    parser.add_argument("--moodle-url", required=True, help="e.g. http://localhost")
    parser.add_argument("--token", required=True)
    parser.add_argument("--course-fullname", required=True)
    parser.add_argument("--course-shortname", required=True)
    parser.add_argument("--category", default=1, type=int)
    parser.add_argument("--userid", default=0, type=int, help="userid used in pluginfile URLs")
    parser.add_argument("--demo-attach", default="/mnt/data/sample.pdf", help="optional demo file to also upload")
    args = parser.parse_args()

    base = args.moodle_url.rstrip("/")
    token = args.token
    pagedir = Path(args.pagedir)
    LOG.info("Agent E (Page-mode) starting import")

    # 1. create course
    LOG.info("Creating course: %s / %s", args.course_fullname, args.course_shortname)
    courseid = create_course(base, token, args.course_fullname, args.course_shortname, args.category)
    LOG.info("Created course id=%s", courseid)

    # 2. load index
    index_data = json.loads(Path(args.index).read_text(encoding="utf8"))

    # 3. iterate topics
    for idx_num, entry in enumerate(index_data, start=1):
        filebase = Path(entry["file"]).stem
        html_in = pagedir / (filebase + "_with_images.html")
        if not html_in.exists():
            LOG.warning("Missing file %s — skipping", html_in)
            continue
        LOG.info("Processing topic %d -> %s", idx_num, html_in.name)
        html_text = html_in.read_text(encoding="utf8")

        # find local images
        local_images = find_local_images(html_text, pagedir)
        LOG.info("Found %d local images", len(local_images))

        uploaded_map = {}
        for p in local_images:
            try:
                itemid = upload_file_to_draft(base, token, p)
                uploaded_map[p.name] = itemid
                LOG.info("Uploaded %s -> draft %s", p.name, itemid)
            except Exception as e:
                LOG.exception("Upload failed for %s: %s", p, e)

        # rewrite html to pluginfile user/draft urls
        new_html = rewrite_images_to_pluginfile(html_text, uploaded_map, base, userid=args.userid)

        # create page module in section idx_num
        title = entry.get("title") or f"Topic {idx_num}"
        try:
            res = create_page_module(base, token, courseid, idx_num, title, new_html)
            LOG.info("Created page module for topic %d -> response keys: %s", idx_num, list(res.keys()) if isinstance(res, dict) else type(res))
        except Exception as e:
            LOG.exception("Failed to create page module for topic %d: %s", idx_num, e)

    # optional demo attach
    if args.demo_attach:
        demo = Path(args.demo_attach)
        if demo.exists():
            try:
                did = upload_file_to_draft(base, token, demo)
                LOG.info("Uploaded demo attach %s -> draft %s", demo.name, did)
            except Exception as e:
                LOG.exception("Demo attach upload failed: %s", e)

    LOG.info("Agent E (Page-mode) finished.")

if __name__ == "__main__":
    main()
