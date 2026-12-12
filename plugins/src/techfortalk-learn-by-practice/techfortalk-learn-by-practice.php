<?php
/**
 * Plugin Name: Learn by Practice (Tech For Talk)
 * Description: Topic-based C++ practice questions with instant feedback. Upload topic files or extra questions at any time from the admin page.
 * Version: 1.2.6
 * Requires at least: 6.0
 * Requires PHP: 7.4
 * License: GPL-2.0-or-later
 * Text Domain: tft-practice
 */
if (!defined('ABSPATH')) { exit; }

define('TFTP_VERSION', '1.2.6');
define('TFTP_DB_VERSION', '2');
define('TFTP_FILE', __FILE__);
define('TFTP_DIR', __DIR__);

require_once TFTP_DIR . '/includes/class-tftp-store.php';
require_once TFTP_DIR . '/includes/class-tftp-access.php';
require_once TFTP_DIR . '/includes/class-tftp-importer.php';
require_once TFTP_DIR . '/includes/class-tftp-rest.php';
require_once TFTP_DIR . '/includes/class-tftp-frontend.php';
require_once TFTP_DIR . '/includes/class-tftp-admin.php';

register_activation_hook(__FILE__, ['TFTP_Store', 'install']);
add_action('plugins_loaded', ['TFTP_Store', 'maybe_upgrade']);
add_action('rest_api_init', ['TFTP_Rest', 'register']);
add_action('init', ['TFTP_Frontend', 'register']);
if (is_admin()) { TFTP_Admin::init(); }
