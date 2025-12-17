VGen Webservice plugin v2
=========================
Om Shree Ganeshay Namah
=========================

Install:
1. Place the folder local/vgenws in your Moodle root.
2. On the server run:
   sudo -u www-data php /var/www/html/moodle/admin/cli/upgrade.php
   (or open the site in browser and follow the notifications to install the plugin)

3. Add the functions to your external service:
   Site administration -> Server -> Web services -> External services -> vgen_course_import
   - Add: local_vgenws_store_file
   - Add: local_vgenws_create_page_with_files

4. Ensure token user (the user you generated the token for) has capability:
   - moodle/course:manageactivities (at course context)
   - optional: moodle/course:managefiles, moodle/course:update

Usage (example flow from your Python script):

1) Upload all images into the SAME draft area:
   - Call local_vgenws_store_file for the first file with draftitemid=0 (server returns itemid)
   - For subsequent files reuse that returned itemid (pass draftitemid param) so all files go into the same one

2) Prepare HTML that references images as:
   /pluginfile.php/{userid}/user/draft/{draftitemid}/image.png
   e.g. /pluginfile.php/3/user/draft/12345/myimage.png

3) Call local_vgenws_create_page_with_files with:
   courseid, section (1..n), title, html, draftitemid

The plugin will create the Page and move the draft files into the module content area automatically.
