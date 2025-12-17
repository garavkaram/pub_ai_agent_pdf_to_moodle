#!/usr/bin/env python3
# Om Shree Ganeshay Namah
# Agent E — Moodle Importer (Page activity mode) - fixed & consolidated
#
# Creates one Moodle Page activity per topic, uploads images into a single draft item,
# rewrites <img> references to pluginfile.php draft URLs, and calls a WS to create the Page.
#
# Usage (example):
# python src/agent_e_moodle_importer_pages_fixed.py \
#   --index outputs/topic_pages/index.json \
#   --pagedir outputs/topic_pages \
#   --moodle-url http://localhost \
#   --token YOURTOKEN \
#   --course-fullname "Grade 2 - Vegetables" \
#   --course-shortname "G2-VEG"

import argparse
import base64
import json
import logging
import mimetypes
import re
from pathlib import Path
from typing import Dict, List, Optional
import requests

LOG = logging.getLogger("AgentE-pages")
LOG.setLevel(logging.INFO)
LOG.addHandler(logging.StreamHandler())

IMG_SRC_RE = re.compile(r'<img[^>]+src=(?P<q>["\'])(?P<src>.*?)(?P=q)', flags=re.IGNORECASE)

def post_rest(base_url: str, wsfunction: str, token: str, params: Dict[str, str], timeout: int = 60):
    url = base_url.rstrip("/") + "/webservice/rest/server.php"
    payload = {"wstoken": token, "moodlewsrestformat": "json", "wsfunction": wsfunction}
    payload.update(params)
    LOG.debug("POST %s -> %s (params keys: %s)", wsfunction, url, list(params.keys())[:12])
    r = requests.post(url, data=payload, timeout=timeout)
    try:
        r.raise_for_status()
    except Exception as e:
        LOG.error("HTTP error calling %s: %s\nResponse first 2000 chars:\n%s", wsfunction, e, r.text[:2000])
        raise
    try:
        j = r.json()
    except Exception:
        LOG.error("Non-JSON response from Moodle (first 2000 chars):\n%s", r.text[:2000])
        raise
    if isinstance(j, dict) and j.get("exception"):
        LOG.error("Moodle WS returned exception: %s", j)
        raise RuntimeError(j)
    return j

def get_site_userid(base_url: str, token: str) -> int:
    j = post_rest(base_url, "core_webservice_get_site_info", token, {})
    return int(j.get("userid", 0))

def upload_file_via_store_file_ws(base_url: str, token: str, filepath: Path, draftitemid: int = 0) -> int:
    """
    Use the local_vgenws_store_file WS function (base64) which supports specifying draftitemid.
    Upload multiple files with the same draftitemid so they all land in same draft area.
    Returns the draftitemid used (the function returns itemid).
    """
    p = Path(filepath)
    if not p.exists():
        raise FileNotFoundError(p)
    data = p.read_bytes()
    b64 = base64.b64encode(data).decode("ascii")
    params = {
        "filename": str(p.name),
        "content": b64,
        "draftitemid": str(draftitemid)
    }
    LOG.info("Uploading (store_file WS) %s (draft=%s)", p.name, draftitemid)
    res = post_rest(base_url, "local_vgenws_store_file", token, params, timeout=180)
    # res shape: { "itemid": 12345, "filename": "..." }
    return int(res["itemid"])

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
      <img src="images/foo.png"> -> <img src="https://moodle/pluginfile.php/{userid}/user/draft/{draftid}/foo.png">
    uploaded_map maps filename -> draftitemid
    (All files should have been uploaded into same draftid for that page; we use uploaded_map[name]).
    """
    def repl(m):
        src = m.group("src")
        for name, draftid in uploaded_map.items():
            if src.endswith(name):
                filename = Path(name).name
                return f'src="{base_url.rstrip("/")}/pluginfile.php/{userid}/user/draft/{draftid}/{filename}"'
        return m.group(0)
    return IMG_SRC_RE.sub(repl, html_text)

def create_course(base_url: str, token: str, fullname: str, shortname: str, categoryid: int = 1) -> int:
    params = {
        "courses[0][fullname]": str(fullname),
        "courses[0][shortname]": str(shortname),
        "courses[0][categoryid]": str(categoryid),
        "courses[0][visible]": "1"
    }
    res = post_rest(base_url, "core_course_create_courses", token, params)
    if isinstance(res, list) and res and "id" in res[0]:
        return int(res[0]["id"])
    LOG.error("Unexpected core_course_create_courses response: %s", res)
    raise RuntimeError("course creation failed")

def create_page_module(base_url: str, token: str, courseid: int, section: int, title: str, html: str, draftitemid: int = 0):
    """
    Call local_vgenws_create_page_with_files webservice (the one we implemented).
    All params are strings (Moodle expects that over REST).
    """
    params = {
        "courseid": str(courseid),
        "section": str(section),
        "title": str(title),
        "html": str(html),
        "draftitemid": str(draftitemid),
        "visible": "1",
        "intro": str(title),
        "introformat": "1",
    }
    res = post_rest(base_url, "local_vgenws_create_page_with_files", token, params, timeout=180)
    return res

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--index", required=True, help="index.json path")
    p.add_argument("--pagedir", required=True, help="dir with *_with_images.html and images/")
    p.add_argument("--moodle-url", required=True, help="e.g. http://localhost")
    p.add_argument("--token", required=True)
    p.add_argument("--course-fullname", required=True)
    p.add_argument("--course-shortname", required=True)
    p.add_argument("--category", default=1, type=int)
    p.add_argument("--userid", default=None, type=int, help="Optionally override userid used in pluginfile URLs (by default use token owner)")
    p.add_argument("--demo-attach", default=None, help="optional demo file to also upload")
    args = p.parse_args()

    base = args.moodle_url.rstrip("/")
    token = args.token
    pagedir = Path(args.pagedir)

    LOG.info("Agent E (Page-mode) starting import")
    LOG.info("Fetching token owner userid...")
    try:
        token_userid = get_site_userid(base, token)
        LOG.info("Token owner userid = %s", token_userid)
    except Exception as e:
        LOG.warning("Could not determine token user id: %s. Will use userid=0 in pluginfile urls.", e)
        token_userid = 0

    # If CLI provided explicit userid, prefer it
    pluginfile_userid = args.userid if args.userid is not None else token_userid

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

        # find local images and upload them into a single draft area
        local_images = find_local_images(html_text, pagedir)
        LOG.info("Found %d local images", len(local_images))

        uploaded_map: Dict[str,int] = {}
        draftid_for_topic: Optional[int] = None
        if local_images:
            # create first file in draftid=0 to obtain an itemid, reuse that for subsequent files
            for i, pth in enumerate(local_images):
                try:
                    if draftid_for_topic is None:
                        # pass draftitemid=0 to create a new draft item
                        draftid_for_topic = upload_file_via_store_file_ws(base, token, pth, draftitemid=0)
                        uploaded_map[pth.name] = draftid_for_topic
                        LOG.info("Uploaded %s -> draft %s (new)", pth.name, draftid_for_topic)
                    else:
                        # reuse the draftid so file ends up in same draft area
                        did = upload_file_via_store_file_ws(base, token, pth, draftitemid=draftid_for_topic)
                        uploaded_map[pth.name] = draftid_for_topic  # all files share same draftid
                        LOG.info("Uploaded %s -> draft %s (reused)", pth.name, draftid_for_topic)
                except Exception as e:
                    LOG.exception("Upload failed for %s: %s", pth, e)
                    # continue to next image
        else:
            draftid_for_topic = 0

        # rewrite html to pluginfile user/draft urls (use pluginfile_userid)
        new_html = rewrite_images_to_pluginfile(html_text, uploaded_map, base, userid=pluginfile_userid)

        # create page module in section idx_num
        title = entry.get("title") or f"Topic {idx_num}"
        try:
            res = create_page_module(base, token, courseid, idx_num, title, new_html, draftitemid=draftid_for_topic or 0)
            LOG.info("Created page module for topic %d -> response keys: %s", idx_num, list(res.keys()) if isinstance(res, dict) else type(res))
        except Exception as e:
            LOG.exception("Failed to create page module for topic %d: %s", idx_num, e)

    # optional demo attach
    if args.demo_attach:
        demo = Path(args.demo_attach)
        if demo.exists():
            try:
                did = upload_file_via_store_file_ws(base, token, demo, draftitemid=0)
                LOG.info("Uploaded demo attach %s -> draft %s", demo.name, did)
            except Exception as e:
                LOG.exception("Demo attach upload failed: %s", e)

    LOG.info("Agent E (Page-mode) finished.")

if __name__ == "__main__":
    main()
