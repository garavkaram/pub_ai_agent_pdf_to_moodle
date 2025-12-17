<?php
// externallib.php - VGen Webservice
// Om Shree Ganeshay Namah

defined('MOODLE_INTERNAL') || die();

require_once($CFG->libdir . '/externallib.php');
require_once($CFG->dirroot . '/course/lib.php');
require_once($CFG->libdir . '/filelib.php');

class local_vgenws_external extends external_api {

    // -------------------------
    // store_file parameters
    // -------------------------
    public static function store_file_parameters() {
        return new external_function_parameters([
            'filename'   => new external_value(PARAM_TEXT, 'Filename, e.g. image.png'),
            'content'    => new external_value(PARAM_RAW, 'Base64-encoded file content'),
            'draftitemid'=> new external_value(PARAM_INT, 'Optional draftitemid to reuse (0 = create new)', VALUE_DEFAULT, 0),
        ]);
    }

    /**
     * Store a file in the current user's draft area. Returns itemid and filename.
     */
    public static function store_file($filename, $content, $draftitemid = 0) {
        global $USER;

        $params = self::validate_parameters(self::store_file_parameters(),
            ['filename' => $filename, 'content' => $content, 'draftitemid' => $draftitemid]
        );

        // require login / capability
        if (empty($USER->id)) {
            throw new moodle_exception('requirelogin', 'error');
        }

        // create draftitemid if not provided
        if (empty($params['draftitemid'])) {
            $draftitemid = file_get_unused_draft_itemid();
        } else {
            $draftitemid = (int)$params['draftitemid'];
        }

        $fs = get_file_storage();

        $decoded = base64_decode($params['content']);
        if ($decoded === false) {
            throw new invalid_parameter_exception('Invalid base64 content');
        }

        $context = context_user::instance($USER->id);

        $filerecord = [
            'contextid' => $context->id,
            'component' => 'user',
            'filearea'  => 'draft',
            'itemid'    => $draftitemid,
            'filepath'  => '/',
            'filename'  => $params['filename']
        ];

        // if a file with same name exists, overwrite it by deleting first
        $existing = $fs->get_file($context->id, 'user', 'draft', $draftitemid, '/', $params['filename']);
        if ($existing) {
            $existing->delete();
        }

        $fs->create_file_from_string($filerecord, $decoded);

        return ['itemid' => $draftitemid, 'filename' => $params['filename']];
    }

    public static function store_file_returns() {
        return new external_single_structure([
            'itemid'   => new external_value(PARAM_INT, 'Draft item id'),
            'filename' => new external_value(PARAM_TEXT, 'Saved filename'),
        ]);
    }

    // -------------------------
    // create_page_with_files parameters
    // -------------------------
    public static function create_page_with_files_parameters() {
        return new external_function_parameters([
            'courseid'   => new external_value(PARAM_INT, 'Course ID'),
            'section'    => new external_value(PARAM_INT, 'Section number (1..n)'),
            'title'      => new external_value(PARAM_TEXT, 'Page title'),
            'html'       => new external_value(PARAM_RAW, 'HTML content (should reference files in draft area via pluginfile user draft urls)'),
            'draftitemid'=> new external_value(PARAM_INT, 'Draft itemid used for editor files'),
            'visible'    => new external_value(PARAM_INT, 'Visible (1) or hidden (0)', VALUE_DEFAULT, 1),
			'intro' => new external_value(PARAM_RAW, 'Intro text', VALUE_DEFAULT, ''),
			'introformat' => new external_value(PARAM_INT, 'Intro format', VALUE_DEFAULT, FORMAT_HTML),
        ]);
    }

    /**
     * Creates a Page activity using HTML and files in a draft itemid.
     * The HTML should reference images using URLs pointing to the user's draft area:
     * /pluginfile.php/{userid}/user/draft/{draftitemid}/filename.png
     *
     * On saving, Moodle will move files from the draft area into the module's filearea.
     */
//    public static function create_page_with_files($courseid, $section, $title, $html, $draftitemid, $visible = 1) 
	public static function create_page_with_files(
		$courseid,
		$section,
		$title,
		$html,
		$draftitemid,
		$visible = 1,
		$intro = '',
		$introformat = FORMAT_HTML	)
    {
        global $USER, $DB;

        $params = self::validate_parameters(self::create_page_with_files_parameters(), [
            'courseid' => $courseid,
            'section'  => $section,
            'title'    => $title,
            'html'     => $html,
            'draftitemid' => $draftitemid,
            'visible' => $visible,
            'intro' => $intro,
            'introformat' => $introformat,        
		]);

        $course = get_course($params['courseid']);
        $context = context_course::instance($course->id);

        // capability check: user must be able to manage activities in course
        require_capability('moodle/course:manageactivities', $context);

        // Build moduleinfo (as expected by create_module)
        $moduleinfo = new stdClass();


		$moduleinfo->course = $course->id;
		$moduleinfo->modulename = 'page';
		$moduleinfo->name = $params['title'];
		$moduleinfo->section = $params['section'];
		$moduleinfo->visible = $params['visible'];

		$moduleinfo->intro = $params['intro'];
		$moduleinfo->introformat = $params['introformat'];

		$moduleinfo->content = $params['html'];
		$moduleinfo->contentformat = FORMAT_HTML;

		$moduleinfo->contenteditor = [
			'text' => $params['html'],
			'format' => FORMAT_HTML,
			'itemid' => (int)$params['draftitemid']
		];

		// <<< ADD THIS MISSING OBJECT >>>
        $moduleinfo->introeditor = [
            'text' => $params['intro'],
            'format' => $params['introformat'],
            'itemid' => 0 // Intro typically doesn't use the draft item
        ];
        // <<< END FIX >>>
        
		$moduleinfo->display = 0;                // <-- REQUIRED
		$moduleinfo->displayoptions = '';        // <-- REQUIRED
		$moduleinfo->contenttrust = 0;           // <-- REQUIRED
		// <--- ADD THIS LINE --->
        $moduleinfo->pagetype = 'content'; 
        // <--------------------->		
		try {
			error_log("VGENWS moduleinfo: " . json_encode((array)$moduleinfo));
		} catch (Exception $e) {
			error_log("VGENWS moduleinfo json encode failed: " . $e->getMessage());
		}
        // create the module (this will move editor files from draft -> module filearea)

		// Wrap create_module to log any exception trace.
		try {
			$cm = create_module($moduleinfo);
		} catch (Exception $e) {
			// Log full exception message and trace to Apache error log.
			error_log("VGENWS create_module exception: " . $e->getMessage());
			if (isset($e->debuginfo)) {
				error_log("VGENWS create_module debuginfo: " . $e->debuginfo);
			}
			error_log("VGENWS exception trace: " . print_r($e, true));
			// Rethrow to preserve original webservice error behaviour.
			throw $e;
		}


//		$context = context_module::instance($cm->id);
		$context = context_module::instance($cm->coursemodule);

		try {
			file_save_draft_area_files(
			$draftitemid,
			$context->id,
			'mod_page',
			'content',
			$cm->instance, // The Page INSTANCE ID
//			array('subdirs' => 0)
			// Change subdirs=0 (which causes filepath='/')
			// to force it into subdirectory '0' which some Moodle filters expect.
			array('subdirs' => 1, 'maxfiles' => -1, 'accepted_types' => '*', 'defaultpath' => '/0/')
			);
		} catch (Exception $e) {
		// 3. THROW A WEBSERVICE EXCEPTION TO SEND THE ERROR MESSAGE BACK
		throw new webservice_exception(
			$e->getMessage(),
			$e->getCode(),
			null,
			null,
			'File Transfer Failed: ' . $e->getMessage()
		);
	}
	
	

        // return course module id and module id
        return [
            'courseid' => $course->id,
            'cmid'     => $cm->coursemodule,
            'module'   => $cm->module,
            'instance' => $cm->instance,
            'status'   => 'ok'
        ];
    }

    public static function create_page_with_files_returns() {
        return new external_single_structure([
            'courseid' => new external_value(PARAM_INT, 'Course id'),
            'cmid'     => new external_value(PARAM_INT, 'Course module id'),
            'module'   => new external_value(PARAM_INT, 'Module id'),
            'instance' => new external_value(PARAM_INT, 'Instance id'),
            'status'   => new external_value(PARAM_TEXT, 'Status'),
        ]);
    }
}
