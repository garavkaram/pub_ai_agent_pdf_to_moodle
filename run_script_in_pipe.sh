#!/usr/bin/env bash
# Om Shree Ganeshay Namah

set -euo pipefail

export MOODLE_TOKEN="your_moodle_ws_token_here"
export COURSE_NAME="Grade 2 - Vegetables"
export COURSE_SHORT="G2-VEG"
export GEMINI_API_KEY="Your key Not Mine. If you ever encounter my key uploaded by chance, keep it to youself. Do not report/discuss and Do not misuse."


pause() {
  echo
  read -n 1 -s -r -p "Press any key to continue..."
  echo
}

echo "=== Phase 1: Extract ==="
python src/phase1_extract_chunk.py "$1"
pause

echo "=== Phase 2: Reduce ==="
python src/phase2_reduce.py
pause

echo "=== Phase 3: HTML ==="
python src/agent_generate_topics_html.py
pause

echo "=== Phase 4: Images ==="
python src/agent_image_injector_local.py
pause

echo "=== Phase 5: Moodle Upload ==="
python src/agent_e_moodle_importer_pages_fixed.py \
  --index outputs/topic_pages/index.json \
  --pagedir outputs/topic_pages \
  --moodle-url http://localhost \
  --token "$MOODLE_TOKEN" \
  --course-fullname "$COURSE_NAME" \
  --course-shortname "$COURSE_SHORT"
pause

echo "=== DONE ==="
