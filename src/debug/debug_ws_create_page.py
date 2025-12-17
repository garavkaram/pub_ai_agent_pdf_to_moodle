#!/usr/bin/env python3
# debug_ws_create_page.py
# Om Shree Ganeshay Namah

import requests, json, sys
BASE = "http://localhost/webservice/rest/server.php"
TOKEN = "eef703feadb1116ff32c5e2f65710972"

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
    return j

print("1) Fetching site info...")
si = call_ws("core_webservice_get_site_info", {})
print(json.dumps(si, indent=2))

print("\n2) Listing courses via core_course_get_courses (first 20)...")
# courses = call_ws("core_course_get_courses", {"options[0][name]":"ids", "options[0][value]":""})
courses = call_ws("core_course_get_courses", {})
# fallback: try get_courses_by_field if needed
try:
    print("Got courses length:", len(courses))
    # print first few
    for c in courses[:10]:
        print("id:", c.get("id"), "fullname:", c.get("fullname"), "shortname:", c.get("shortname"))
except Exception as e:
    print("core_course_get_courses failed:", courses)

# Use an actual existing course id from above output. Replace if necessary.
# If you saw a course id in the list use that; here I'll try to select the first course id > 1.
courseid = None
for c in courses:
    if isinstance(c.get("id"), int) and c.get("id") > 1:
        courseid = c.get("id")
        break
if not courseid:
    print("ERROR: couldn't select a course id from core_course_get_courses output. Abort.")
    sys.exit(1)

print("\nSelected courseid =", courseid)

print("\n3) Attempting minimal 	_page_with_files call using minimal content (draftitemid=0)...")

draft = call_ws("local_vgenws_store_file", {
    "filename": "empty.txt",
    "content": "",
    "draftitemid": 0
})

draftitemid = draft["itemid"]

payload = {
    "courseid": courseid,   # plugin expects courseid (int)
    "section": 1,
    "title": "TEST PAGE - small",
    "html": "<p>test</p>",
    "draftitemid": draftitemid,
    "visible": 1,
    "intro": "",
    "introformat": 1,
#    "contentformat": 1,
}
try:
    res = call_ws("local_vgenws_create_page_with_files", payload)
    print("Create result:", json.dumps(res, indent=2))
except Exception as e:
    # print raw response if available
    try:
        print("Exception:", e)
        print("Response content:", e.args[0])
    except Exception:
        pass
    # Try to call with slightly different names (alternate mapping)
    print("\n4) Trying alternate parameter names (fallback):")
    payload2 = {
        "course": str(courseid),
        "section": "1",
        "name": "TEST PAGE - alt",
        "content": "<p>test</p>",
        "contentformat": "1",
        "draftitemid": "0",
        "visible": "1"
    }
    try:
        res2 = call_ws("local_vgenws_create_page_with_files", payload2)
        print("Alt create result:", json.dumps(res2, indent=2))
    except Exception as e2:
        print("Alt attempt failed:", e2)
        try:
            print("Alt response:", e2.args[0])
        except:
            pass
