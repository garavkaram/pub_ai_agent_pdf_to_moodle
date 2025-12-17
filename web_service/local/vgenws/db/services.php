<?php
// db/services.php
// Om Shree Ganeshay Namah

defined('MOODLE_INTERNAL') || die();

$services = [
    'vgen_course_import' => [
        'functions' => [
            'local_vgenws_store_file',
            'local_vgenws_create_page_with_files',
            // Very important core functions:
            'core_webservice_get_site_info',
            'core_course_get_courses_by_field',
            'core_course_get_courses',
            'core_course_create_courses',
            'core_course_create_modules',
        ],
        'restrictedusers' => 0,      // allow token users
        'enabled' => 1,
        'shortname' => 'vgen_course_import',
        'downloadfiles' => 1,
        'uploadfiles' => 1,
    ],
];

$functions = [
    'local_vgenws_store_file' => [
        'classname'   => 'local_vgenws_external',
        'methodname'  => 'store_file',
        'classpath'   => 'local/vgenws/externallib.php',
        'type'        => 'write',
        'capabilities'=> '',
    ],

    'local_vgenws_create_page_with_files' => [
        'classname'   => 'local_vgenws_external',
        'methodname'  => 'create_page_with_files',
        'classpath'   => 'local/vgenws/externallib.php',
        'type'        => 'write',
        'capabilities'=> '',
    ],
    
    'local_vgenws_pluginfile' => [
        'classname'   => 'local_vgenws_pluginfile',
        'classpath'   => 'local/vgenws/lib.php',
        'methodname'  => 'pluginfile',
        'type'        => 'read',
        'services'    => [MOODLE_OFFICIAL_MOBILE_SERVICE],
    ],
];
