#!/usr/bin/env python3
# debug_check_moodle_files.py
# Om Shree Ganeshay Namah

import pymysql
import sys

# CONFIG — change as needed
DB_HOST = "localhost"
DB_USER = "moodle"        # your DB user
DB_PASS = "StrongPassword123"  # your DB password
DB_NAME = "moodle"
DB_PORT = 3306

# CMID you got from WS response (course module id). Put the exact CMID you see in WS output.
CMID = 1197

# filename you uploaded (for quick lookup)
FILENAME = "test.png"

def main():
    conn = pymysql.connect(host=DB_HOST, user=DB_USER, password=DB_PASS, database=DB_NAME, port=DB_PORT,
                           cursorclass=pymysql.cursors.DictCursor)
    try:
        with conn.cursor() as cur:
            print("1) find context id for module (CONTEXT_MODULE = 70) for CMID =", CMID)
            cur.execute("SELECT id, contextlevel, instanceid FROM mdl_context WHERE contextlevel = 70 AND instanceid = %s", (CMID,))
            rows = cur.fetchall()
            print("context rows:", rows)

            if rows:
                ctxid = rows[0]["id"]
            else:
                print("No context found for that CMID. Exiting.")
                return

            print("\n2) list files for that context id:", ctxid)
            cur.execute("""
                SELECT id, contextid, component, filearea, itemid, filepath, filename
                FROM mdl_files
                WHERE contextid = %s
                ORDER BY id DESC
            """, (ctxid,))
            files = cur.fetchall()
            for f in files[:50]:
                print(f)

            print("\n3) list mod_page content files matching filename:", FILENAME)
            cur.execute("""
                SELECT id, contextid, component, filearea, itemid, filepath, filename
                FROM mdl_files
                WHERE component = 'mod_page' AND filearea = 'content' AND filename = %s
                ORDER BY id DESC
            """, (FILENAME,))
            match = cur.fetchall()
            if not match:
                print("No mod_page content files found for filename -> likely files still in draft.")
            else:
                for m in match:
                    print("mod_page file row:", m)
                    # build pluginfile URL:
                    ctx = m["contextid"]
                    filearea = m["filearea"]
                    itemid = m["itemid"]
                    path = m["filepath"]
                    fname = m["filename"]
                    # pluginfile URL format (Moodle will serve with pluginfile.php)
                    url_path = f"/pluginfile.php/{ctx}/{m['component']}/{filearea}/{itemid}{path}{fname}"
                    print("expected pluginfile URL:", url_path)

    finally:
        conn.close()

if __name__ == "__main__":
    main()
