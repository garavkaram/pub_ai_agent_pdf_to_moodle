#!/usr/bin/env python3
# Om Shree Ganeshay Namah

# demo: upload files then create page via local_vgenws plugin

import base64, requests, json, os, sys
from pathlib import Path

BASE = "http://localhost/webservice/rest/server.php"
# TOKEN = "89fe2a8e6d82b68c57abb13410e4be61"   # your token
TOKEN = "eef703feadb1116ff32c5e2f65710972"   # your token

HEADERS = {"Content-Type": "application/x-www-form-urlencoded"}

def call_ws(wsfunction, params):
    payload = {
        "wstoken": TOKEN,
        "moodlewsrestformat": "json",
        "wsfunction": wsfunction
    }
    payload.update(params)
    r = requests.post(BASE, data=payload, timeout=120)
    r.raise_for_status()
    j = r.json()
    if isinstance(j, dict) and j.get("exception"):
        raise RuntimeError(f"Moodle error: {j}")
    return j

def store_file(filepath, draftitemid=0):
    p = Path(filepath)
    data = p.read_bytes()
    b64 = base64.b64encode(data).decode("ascii")
    res = call_ws("local_vgenws_store_file", {
        "filename": p.name,
        "content": b64,
        "draftitemid": str(draftitemid)
    })
    return res  # { itemid, filename }

# Example usage:
if __name__ == "__main__":
    # Example files — using the uploaded sample file path as example
    # replace with PNGs from your outputs/topic_pages/images/...
    f1 = "/home/ros24/vgen/outputs/topic_pages/images/02_the_story_of_mini_and_the_market_1_mini_and_her_father_at_a_busy_market_stall_with_baskets_of_fresh_vegetables.png"   # example uploaded file you had
    f2 = "/home/ros24/vgen/outputs/topic_pages/images/02_the_story_of_mini_and_the_market_1_mini_and_her_father_at_a_busy_market_stall_with_baskets_of_fresh_vegetables.png"   # duplicate just for demo; replace with different files

    print("Uploading first file (will create draftitemid)...")
    r1 = store_file(f1, draftitemid=0)
    draftid = r1["itemid"]
    print("draftid:", draftid, "filename:", r1["filename"])

    print("Uploading second file into same draft area...")
    r2 = store_file(f2, draftitemid=draftid)
    print("ok:", r2)

    # Prepare example HTML referencing the draft pluginfile URLs
    userid = 0  # Moodle will substitute actual user in pluginfile URL during module save; for webservice the URL pattern uses the real userid of token owner
    # But the HTML should use the actual user id of the token user. If your API token belongs to user id X, replace {userid} with that X.
    # For demo we attempt to fetch site info to know userid:
    try:
        si = call_ws("core_webservice_get_site_info", {})
        userid = si.get("userid", 0)
        print("Token user id:", userid)
    except Exception as e:
        print("Could not get site info:", e)

    html = f'''
    <h2>Demo Page</h2>
    <p>This page created by VGen import</p>
    <p><img src="/pluginfile.php/{userid}/user/draft/{draftid}/{Path(f1).name}" alt="file1"></p>
    <p><img src="/pluginfile.php/{userid}/user/draft/{draftid}/{Path(f2).name}" alt="file2"></p>
    '''

    # Create Page in course 31, section 1
    courseid = 8
    section = 1
    title = "Automated Page - Demo"

    print("Creating page module...")
    # res = call_ws("local_vgenws_create_page_with_files", {
        # "courseid": str(courseid),
        # "section": str(section),
        # "title": title,
        # "html": html,
        # "draftitemid": str(draftid),
        # "visible": "1"
    # })
    res = call_ws("local_vgenws_create_page_with_files", {
        "courseid": str(courseid),
        "section": str(section),
        "title": title,
        "html": html,
        "draftitemid": str(draftid),
        "visible": "1"
    })
    print("create result:", res)
