<?php
// lib.php 
// Om Shree Ganeshay Namah

defined('MOODLE_INTERNAL') || die();

/**
 * File serving for local_vgenws created pages.
 */
function local_vgenws_pluginfile($course, $cm, $context, $filearea, $args, $forcedownload, array $options=array()) {

    // ONLY allow mod_page CONTENT
    if ($filearea !== 'content') {
        return false;
    }

    require_login($course, true, $cm);

    $fs = get_file_storage();

    $itemid = array_shift($args);
    $filepath = '/';
    $filename = array_pop($args);

    $file = $fs->get_file($context->id, 'mod_page', 'content', $itemid, $filepath, $filename);

    if (!$file) {
        return send_file_not_found();
    }

    send_stored_file($file); // defaults are OK
}
