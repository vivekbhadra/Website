<?php
// Runs only when the plugin is deleted from the Plugins screen.
// Topics and questions are kept unless the admin explicitly opted in to removing them.
if (!defined('WP_UNINSTALL_PLUGIN')) { exit; }

if (get_option('tftp_delete_data_on_uninstall', '0') === '1') {
    global $wpdb;
    $wpdb->query("DROP TABLE IF EXISTS {$wpdb->prefix}tftp_questions");
    $wpdb->query("DROP TABLE IF EXISTS {$wpdb->prefix}tftp_topics");
    delete_option('tftp_db_version');
    delete_option('tftp_delete_data_on_uninstall');
}
