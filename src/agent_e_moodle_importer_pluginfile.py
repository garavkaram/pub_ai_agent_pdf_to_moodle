#!/usr/bin/env python3
# Om Shree Ganeshay Namah
# Agent E — Moodle Importer (Page activity mode) with @@PLUGINFILE@@ handling + HTML sanitization
#
# Creates one Moodle Page activity per topic, uploads images into a single draft item per page
# using local_vgenws_store_file, replaces local image src with @@PLUGINFILE@@/filename, sanitizes
# attribute values to avoid broken tags, and calls local_vgenws_create_page_with_files to create the module.

import argparse
import base64
import json
import logging
import mimetypes
import os
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional

import requests
from bs4 import BeautifulSoup

LOG = logging.getLogger("AgentE-pluginfile-fixed")
LOG.setLevel(logging.DEBUG)
sh = logging.StreamHandler()
sh.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
LOG.addHandler(sh)

IMG_SRC_RE = re.compile(r'<img[^>]+src=(?P<q>["\'])(?P<src>.*?)(?P=q)', flags=re.IGNORECASE)
DEFAULT_TIMEOUT = 60


def post_rest(base_url: str, wsfunction: str, token: str, params: Dict[str, str], timeout: int = DEFAULT_TIMEOUT):
    url = base_url.rstrip("/") + "/webservice/rest/server.php"
    payload = {"wstoken": token, "moodlewsrestformat": "json", "wsfunction": wsfunction}
    payload.update(params)
    LOG.debug("POST %s -> %s (params keys: %s)", wsfunction, url, list(params.keys())[:12])
    try:
        r = requests.post(url, data=payload, timeout=timeout)
    except Exception as e:
        LOG.exception("HTTP request failed for %s: %s", wsfunction, e)
        raise
    try:
        r.raise_for_status()
    except Exception as e:
        LOG.error("HTTP error: %s\nResponse text (first 2000 chars):\n%s", e, r.text[:2000])
        raise
    try:
        j = r.json()
    except Exception:
        LOG.error("Response not JSON (first 2000 chars):\n%s", r.text[:2000])
        raise
    if isinstance(j, dict) and j.get("exception"):
        LOG.error("Moodle WS returned exception for %s: %s", wsfunction, j)
        raise RuntimeError(j)
    return j


def get_site_userid(base_url: str, token: str) -> int:
    try:
        j = post_rest(base_url, "core_webservice_get_site_info", token, {}, timeout=30)
        userid = int(j.get("userid", 0))
        LOG.debug("Token owner userid=%s", userid)
        return userid
    except Exception as e:
        LOG.warning("Could not fetch site info: %s", e)
        return 0


def upload_file_via_store_file_ws(base_url: str, token: str, filepath: Path, draftitemid: int = 0) -> int:
    """
    Use local_vgenws_store_file that accepts a base64 payload and optional draftitemid.
    Returns the draft item id assigned/used (itemid).
    """
    p = Path(filepath)
    if not p.exists():
        raise FileNotFoundError(p)
    b = p.read_bytes()
    b64 = base64.b64encode(b).decode("ascii")
    params = {
        "filename": p.name,
        "content": b64,
        "draftitemid": str(draftitemid)
    }
    # store_file can take time
    res = post_rest(base_url, "local_vgenws_store_file", token, params, timeout=180)
    if not isinstance(res, dict) or "itemid" not in res:
        LOG.error("Unexpected store_file response: %s", res)
        raise RuntimeError("store_file unexpected response")
    itemid = int(res["itemid"])
    LOG.debug("store_file returned itemid=%s for %s", itemid, p.name)
    return itemid


def find_local_images(html_text: str, pagedir: Path) -> List[Path]:
    imgs = []
    for m in IMG_SRC_RE.finditer(html_text):
        src = m.group("src").strip()
        # skip absolute or data URIs
        if src.startswith(("http://", "https://", "data:", "file:")):
            continue
        # treat relative paths; normalize relative to pagedir
        p = (pagedir / src).resolve()
        if p.exists():
            imgs.append(p)
        else:
            # sometimes src may include "./images/foo.png" or "images/foo.png"
            alt = (pagedir / os.path.basename(src)).resolve()
            if alt.exists():
                imgs.append(alt)
    # dedupe while preserving order
    seen = set()
    out = []
    for p in imgs:
        if str(p) not in seen:
            out.append(p)
            seen.add(str(p))
    return out


def rewrite_to_pluginfile_atmark(html_text: str, uploaded_map: Dict[str, int]):
    """
    Replace occurrences referencing local file names with @@PLUGINFILE@@/filename
    uploaded_map maps filename -> draftid (we only need filename for @@PLUGINFILE@@).
    Returns transformed html.
    """
    def repl(m):
        src = m.group("src")
        for name in uploaded_map.keys():
            if src.endswith(name):
                filename = Path(name).name
                return f'<img src="@@PLUGINFILE@@/{filename}"'
        return m.group(0)
    return IMG_SRC_RE.sub(repl, html_text)
    # --- PATTERN ---
    pattern = r'\.png"\/>'
    replacement = r'.png"'
    html = IMG_SRC_RE.sub(repl, html_text)
    print (f"Before html re {html}")
    html = re.sub(pattern, replacement, html)
    print (f"after html re {html}")

def sanitize_html_attributes(html_text: str) -> str:
    """
    Parse HTML and ensure attribute values are properly set/escaped.
    This avoids broken tags when attributes (like alt) contain quotes or special chars.
    Uses BeautifulSoup to reconstruct the HTML safely.
    """
    try:
        soup = BeautifulSoup(html_text, "html.parser")
        # Iterate all tags and ensure attribute values are strings -- BS will handle proper escaping.
        for tag in soup.find_all(True):
            for attr, val in list(tag.attrs.items()):
                # BeautifulSoup may give lists for some attributes (like class)
                if isinstance(val, list):
                    # join classes back to a space-separated string
                    tag[attr] = " ".join(val)
                else:
                    # Ensure it's a string (will be escaped when converted to text)
                    tag[attr] = str(val)
        # Return HTML fragment (not full HTML document)
        cleaned = str(soup) # --- BEFORE (full soup serialize)
        cleaned = soup.decode() # +++ AFTER (preserve original HTML as much as possible)
        return cleaned
    except Exception:
        LOG.exception("sanitize_html_attributes failed — returning original html")
        return html_text


def create_course(base_url: str, token: str, fullname: str, shortname: str, categoryid: int = 1) -> int:
    params = {
        "courses[0][fullname]": str(fullname),
        "courses[0][shortname]": str(shortname),
        "courses[0][categoryid]": str(categoryid),
        "courses[0][visible]": "1",
    }
    res = post_rest(base_url, "core_course_create_courses", token, params, timeout=60)
    if isinstance(res, list) and res and "id" in res[0]:
        cid = int(res[0]["id"])
        LOG.info("Created course id=%s", cid)
        return cid
    LOG.error("Unexpected core_course_create_courses response: %s", res)
    raise RuntimeError("course creation failed")


def create_page_module_localws(base_url: str, token: str, courseid: int, section: int, title: str, html: str, draftitemid: int = 0):
    """
    Call local_vgenws_create_page_with_files (the plugin's WS).
    Provide html (with @@PLUGINFILE@@ entries) and the draftitemid where files were uploaded.
    All params passed as strings to match Moodle REST expectations.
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
    LOG.debug("Calling local_vgenws_create_page_with_files with draftitemid=%s, courseid=%s, section=%s", draftitemid, courseid, section)
    res = post_rest(base_url, "local_vgenws_create_page_with_files", token, params, timeout=180)
    return res


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--index", required=True, help="index.json path")
    parser.add_argument("--pagedir", required=True, help="dir with *_with_images.html and images/")
    parser.add_argument("--moodle-url", required=True, help="e.g. http://localhost")
    parser.add_argument("--token", required=True)
    parser.add_argument("--course-fullname", required=True)
    parser.add_argument("--course-shortname", required=True)
    parser.add_argument("--category", default=1, type=int)
    parser.add_argument("--userid", default=None, type=int, help="Optionally override userid used in pluginfile URLs (not used with @@PLUGINFILE@@)")
    args = parser.parse_args()

    base = args.moodle_url.rstrip("/")
    token = args.token
    pagedir = Path(args.pagedir)

    LOG.info("Agent E (@@PLUGINFILE@@) starting import")
    LOG.info("Fetching token owner userid...")
    token_userid = get_site_userid(base, token)
    LOG.info("Token owner userid = %s", token_userid)

    # 1. create course
    try:
        courseid = create_course(base, token, args.course_fullname, args.course_shortname, args.category)
    except Exception as e:
        LOG.exception("Failed to create course: %s", e)
        sys.exit(1)

    # 2. load index
    try:
        index_data = json.loads(Path(args.index).read_text(encoding="utf8"))
    except Exception as e:
        LOG.exception("Could not read index file %s: %s", args.index, e)
        sys.exit(1)

    # 3. iterate topics and import
    for idx_num, entry in enumerate(index_data, start=1):
        file_field = entry.get("file") or entry.get("filename") or entry.get("path")
        if not file_field:
            LOG.warning("Index entry missing file: %s — skipping", entry)
            continue
        filebase = Path(file_field).stem
        html_in = pagedir / (filebase + "_with_images.html")
        if not html_in.exists():
            LOG.warning("Generated page missing: %s — skipping", html_in)
            continue

        LOG.info("Processing topic %d -> %s", idx_num, html_in.name)
        try:
            html_text = html_in.read_text(encoding="utf8")
        except Exception as e:
            LOG.exception("Failed to read HTML file %s: %s", html_in, e)
            continue

        local_images = find_local_images(html_text, pagedir)
        LOG.info("Found %d local images for %s", len(local_images), html_in.name)

        uploaded_map: Dict[str, int] = {}
        draftid_for_topic: Optional[int] = None

        # Upload all images into a single draft area for this topic using store_file WS.
        if local_images:
            for i, pth in enumerate(local_images):
                try:
                    if draftid_for_topic is None:
                        # create new draft by passing 0
                        draftid_for_topic = upload_file_via_store_file_ws(base, token, pth, draftitemid=0)
                        uploaded_map[pth.name] = draftid_for_topic
                        LOG.info("Uploaded %s -> draft %s (new)", pth.name, draftid_for_topic)
                    else:
                        # reuse the same draftid (store_file supports reusing provided id)
                        _ = upload_file_via_store_file_ws(base, token, pth, draftitemid=draftid_for_topic)
                        uploaded_map[pth.name] = draftid_for_topic
                        LOG.info("Uploaded %s -> draft %s (reused)", pth.name, draftid_for_topic)
                except Exception as e:
                    LOG.exception("Upload failed for %s: %s", pth, e)
                    # continue with other images

            if draftid_for_topic is None:
                LOG.warning("No images uploaded successfully for %s, using draft=0", html_in.name)
                draftid_for_topic = 0
        else:
            draftid_for_topic = 0

        # rewrite HTML to @@PLUGINFILE@@/filename placeholders
        try:
            new_html = rewrite_to_pluginfile_atmark(html_text, uploaded_map)
        except Exception as e:
            LOG.exception("Failed to rewrite HTML image urls for %s: %s", html_in.name, e)
            new_html = html_text

        # sanitize HTML attributes to avoid unescaped quotes breaking tags (this is the important fix)
        try:
            sanitized_html = sanitize_html_attributes(new_html)
            # Debug: show a small snippet of sanitized HTML
            LOG.debug("Sanitized HTML snippet (first 400 chars):\n%s", sanitized_html[:4000].replace("\n", " "))
        except Exception as e:
            LOG.exception("HTML sanitization failed: %s", e)
            sanitized_html = new_html

        # send create page WS
        title = entry.get("title") or f"Topic {idx_num}"
        try:
            res = create_page_module_localws(base, token, courseid, idx_num, title, sanitized_html, draftitemid=draftid_for_topic or 0)
            LOG.info("Created page module for topic %d -> response keys: %s", idx_num, list(res.keys()) if isinstance(res, dict) else type(res))
        except Exception as e:
            LOG.exception("Failed creating page module for topic %d: %s", idx_num, e)
            # continue to next topic

    LOG.info("Agent E finished.")


if __name__ == "__main__":
    main()
