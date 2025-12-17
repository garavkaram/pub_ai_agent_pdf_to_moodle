#!/usr/bin/env python3
# debug_moodle_upload_verbose.py
#
# EXTREME DEBUG VERSION
# Uploads ONE image and creates ONE page using @@PLUGINFILE@@
# Prints everything possible so we can diagnose pluginfile failures.

import base64
import json
import requests
from pathlib import Path
import sys
import traceback

# --------------------------------------------------------------------
#                        HARD-CODED CONFIG
# --------------------------------------------------------------------

MOODLE_URL = "http://localhost"
MOODLE_TOKEN = "eef703feadb1116ff32c5e2f65710972"

COURSE_ID = 1
COURSE_SECTION = 1

IMAGE_FILENAME = "test.png"
IMAGE_PATH = Path(IMAGE_FILENAME)
IMAGE_TITLE = "Debug Test Image"

# WARNING: Try each manually: "", "/", "//", "0/", "0/0/"
PATH_PREFIX = "/"
#safe_prefix = PATH_PREFIX.strip("/")  # remove leading/trailing slashes
safe_prefix = PATH_PREFIX  # remove leading/trailing slashes
# --------------------------------------------------------------------
#                   GENERIC REST POST WITH SUPER DEBUG
# --------------------------------------------------------------------

def post_rest(wsfunction: str, params: dict, timeout: int = 180):
    url = MOODLE_URL.rstrip("/") + "/webservice/rest/server.php"
    payload = {
        "wstoken": MOODLE_TOKEN,
        "moodlewsrestformat": "json",
        "wsfunction": wsfunction
    }
    payload.update(params)

    print("\n============================================================")
    print(f"WS CALL → {wsfunction}")
    print("POST URL:", url)
    print("PARAMETERS:")
    for k,v in payload.items():
        print(f"  {k}: {str(v)[:120]}")
    print("============================================================")

    try:
        r = requests.post(url, data=payload, timeout=timeout)
    except Exception as e:
        print(f"HTTP EXCEPTION DURING POST → {wsfunction}")
        traceback.print_exc()
        raise

    print(f"HTTP STATUS: {r.status_code}")
    print("RAW RESPONSE (FIRST 500 chars):")
    print(r.text[:500])

    try:
        j = r.json()
    except Exception:
        print("❌ RESPONSE IS NOT JSON")
        print(r.text)
        raise

    if isinstance(j, dict) and j.get("exception"):
        print("❌ MOODLE EXCEPTION:")
        print(json.dumps(j, indent=2))
        raise RuntimeError(j)

    print("✔ JSON RESPONSE PARSED OK")
    print(json.dumps(j, indent=2)[:800])
    print("============================================================\n")

    return j

# --------------------------------------------------------------------
#                       STEP 1: Upload File
# --------------------------------------------------------------------

def upload_image():
    print("\n----- STEP 1: READING IMAGE FILE -----")

    if not IMAGE_PATH.exists():
        print(f"❌ File not found: {IMAGE_PATH}")
        raise FileNotFoundError(IMAGE_PATH)

    b = IMAGE_PATH.read_bytes()
    print(f"Image size: {len(b)} bytes")

    b64 = base64.b64encode(b).decode("ascii")
    print(f"Base64 size: {len(b64)} chars")

    params = {
        "filename": IMAGE_FILENAME,
        "content": b64,
        "draftitemid": "0"
    }

    print("\n----- UPLOADING FILE TO DRAFT AREA -----")
    res = post_rest("local_vgenws_store_file", params)

    draft_id = int(res.get("itemid", 0))
    print(f"✔ Uploaded. Draft Item ID: {draft_id}")

    return draft_id

# --------------------------------------------------------------------
#                  STEP 2: Create Page With Image
# --------------------------------------------------------------------

def create_page(draft_id: int):
    print("----- STEP 2: BUILDING HTML -----")

    html_content = f"""
<h2>{IMAGE_TITLE} - Debug Page</h2>

<p><strong>PATH_PREFIX:</strong> <code>{safe_prefix}</code></p>

<p>EXPECTED SRC: <code>@@PLUGINFILE@@{safe_prefix}{IMAGE_FILENAME}</code></p>

<div style="text-align:center;">
    <img src="@@PLUGINFILE@@{safe_prefix}{IMAGE_FILENAME}"
         alt="Debug image should appear"
         style="max-width:350px;border:3px solid blue;">
</div>

<p>If you can see the image above, pluginfile is correct.</p>
"""

    print("----- HTML CONTENT SENT TO MOODLE -----")
    print(html_content)
    print("-------------------------------------------------------")

    params = {
        "courseid": str(COURSE_ID),
        "section": str(COURSE_SECTION),
        "title": IMAGE_TITLE,
        "html": html_content,
        "draftitemid": str(draft_id),
        "intro": f"Debug intro – prefix: {PATH_PREFIX}",
        "introformat": "1",
    }

    print("\n----- CALLING PAGE CREATION API -----")
    res = post_rest("local_vgenws_create_page_with_files", params)

    cmid = res.get("cmid")
    instance = res.get("instance")

    print("\n===== PAGE CREATION SUCCESS =====")
    print("CMID:", cmid)
    print("Instance:", instance)

    print("\nOpen this URL to verify:")
    print(f"{MOODLE_URL}/mod/page/view.php?id={cmid}")
    print("===========================================\n")

# --------------------------------------------------------------------
#                           MAIN
# --------------------------------------------------------------------

if __name__ == "__main__":
    try:
        if not IMAGE_PATH.exists():
            print(f"⚠ Creating placeholder image '{IMAGE_FILENAME}'")
            IMAGE_PATH.write_bytes(b'\x89PNG\r\n')  # minimal PNG header

        draft = upload_image()
        create_page(draft)

        print("\n✔ DEBUG SCRIPT COMPLETED ✔\n")

    except Exception as e:
        print("\n❌ FATAL ERROR")
        print(type(e), e)
        traceback.print_exc()
