   python src/agent_image_injector_local.py \
       --index outputs/topic_pages/index.json \
       --pagedir outputs/topic_pages \
       --model-dir models/sd15_cpu_optimized \
       --device cpu \
       --steps 5


python src/agent_e_moodle_importer.py \
  --index outputs/topic_pages/index.json \
  --pagedir outputs/topic_pages \
  --moodle-url http://localhost \
  --token eef703feadb1116ff32c5e2f65710972 \
  --course-fullname "Grade 2 - Vegetables" \
  --course-shortname "G2-VEG"       

python src/agent_e_moodle_importer_pages.py \
  --index outputs/topic_pages/index.json \
  --pagedir outputs/topic_pages \
  --moodle-url http://localhost \
  --token eef703feadb1116ff32c5e2f65710972 \
  --course-fullname "Grade 2 - Vegetables" \
  --course-shortname "G2-VEG"

python agent_e_moodle_importer_pluginfile.py \
  --index outputs/topic_pages/index.json \
  --pagedir outputs/topic_pages \
  --moodle-url http://localhost \
  --token eef703feadb1116ff32c5e2f65710972 \
  --course-fullname "Grade 2 - Vegetables" \
  --course-shortname "G2-VEG"


SELECT id, contextid, component, filearea, itemid, filepath, filename
FROM mdl_files
WHERE filename = 'test.png'
ORDER BY id DESC
  
#==============
# Install local moodle web service

sudo mkdir /var/www/html/moodle/local/vgenws
sudo cp -r /home/ros24/vgen/web_service/local/vgenws /var/www/html/moodle/local/
sudo chown -R www-data:www-data /var/www/html/moodle/local/vgenws
sudo -u www-data php /var/www/html/moodle/admin/cli/upgrade.php
sudo cp -ri /home/ros24/vgen/moodle_core/moodle/lib/* /var/www/html/moodle/lib/
sudo chown -R www-data:www-data /var/www/html/moodle/lib/
sudo cp -ri /home/ros24/vgen/moodle_core/moodle/mod/page/* /var/www/html/moodle/mod/page/
sudo chown -R www-data:www-data /var/www/html/moodle/mod/page/
find /home/ros24 -type f -name "header.php"


"SELECT  id,  name,  classname,  methodname,  type,  capabilities FROM   mdl_external_functions WHERE  name LIKE '%module%';"

SELECT
    p.name AS page_title,
    p.content AS raw_html_content
FROM
    mdl_page p
JOIN
    mdl_course_modules cm ON cm.instance = p.id
WHERE
    cm.id = 1222
