<?php
if (!defined('ABSPATH')) { exit; }

/**
 * Database access. Two tables: topics, and questions belonging to a topic.
 * Each question's full content is kept in a JSON payload, so the stored copy
 * is exactly what was uploaded (after validation) and can be exported again.
 */
final class TFTP_Store {
    const DIFFICULTIES = ['Easy', 'Medium', 'Hard'];

    public static function topics_table() { global $wpdb; return $wpdb->prefix . 'tftp_topics'; }
    public static function questions_table() { global $wpdb; return $wpdb->prefix . 'tftp_questions'; }

    public static function install() {
        global $wpdb;
        require_once ABSPATH . 'wp-admin/includes/upgrade.php';
        $collate = $wpdb->get_charset_collate();
        $t = self::topics_table();
        $q = self::questions_table();
        dbDelta("CREATE TABLE $t (
            id bigint(20) unsigned NOT NULL AUTO_INCREMENT,
            slug varchar(100) NOT NULL,
            title varchar(200) NOT NULL,
            source varchar(200) NOT NULL DEFAULT '',
            description text NOT NULL,
            page_url varchar(255) NOT NULL DEFAULT '',
            status varchar(20) NOT NULL DEFAULT 'draft',
            access varchar(20) NOT NULL DEFAULT 'everyone',
            sort_order int(11) NOT NULL DEFAULT 0,
            created_at datetime NOT NULL,
            updated_at datetime NOT NULL,
            PRIMARY KEY  (id),
            UNIQUE KEY slug (slug)
        ) ENGINE=InnoDB $collate;");
        dbDelta("CREATE TABLE $q (
            id bigint(20) unsigned NOT NULL AUTO_INCREMENT,
            topic_id bigint(20) unsigned NOT NULL,
            uid varchar(80) NOT NULL,
            position int(11) NOT NULL DEFAULT 0,
            difficulty varchar(10) NOT NULL,
            section varchar(80) NOT NULL DEFAULT '',
            payload longtext NOT NULL,
            created_at datetime NOT NULL,
            updated_at datetime NOT NULL,
            PRIMARY KEY  (id),
            UNIQUE KEY topic_uid (topic_id,uid),
            KEY topic_position (topic_id,position)
        ) ENGINE=InnoDB $collate;");
        update_option('tftp_db_version', TFTP_DB_VERSION, false);
        add_option('tftp_delete_data_on_uninstall', '0', '', false);
    }

    public static function maybe_upgrade() {
        if (get_option('tftp_db_version') !== TFTP_DB_VERSION) { self::install(); }
    }

    private static function now() { return gmdate('Y-m-d H:i:s'); }

    private static function check($result) {
        global $wpdb;
        if ($result === false || $wpdb->last_error) { throw new RuntimeException('Database error: ' . $wpdb->last_error); }
        return $result;
    }

    /* ---------- topics ---------- */

    public static function get_topic($slug) {
        global $wpdb;
        $t = self::topics_table();
        return $wpdb->get_row($wpdb->prepare("SELECT * FROM $t WHERE slug = %s", $slug), ARRAY_A);
    }

    public static function get_topic_by_id($id) {
        global $wpdb;
        $t = self::topics_table();
        return $wpdb->get_row($wpdb->prepare("SELECT * FROM $t WHERE id = %d", $id), ARRAY_A);
    }

    /** All topics with question counts per difficulty. */
    public static function list_topics($published_only = false) {
        global $wpdb;
        $t = self::topics_table();
        $q = self::questions_table();
        $where = $published_only ? "WHERE t.status = 'published'" : '';
        $rows = $wpdb->get_results(
            "SELECT t.*, COUNT(q.id) AS total,
                    SUM(q.difficulty = 'Easy') AS easy,
                    SUM(q.difficulty = 'Medium') AS medium,
                    SUM(q.difficulty = 'Hard') AS hard
             FROM $t t LEFT JOIN $q q ON q.topic_id = t.id
             $where GROUP BY t.id ORDER BY t.sort_order ASC, t.title ASC", ARRAY_A);
        foreach ($rows as &$r) {
            foreach (['total', 'easy', 'medium', 'hard'] as $k) { $r[$k] = (int) $r[$k]; }
        }
        return $rows;
    }

    public static function insert_topic(array $topic) {
        global $wpdb;
        self::check($wpdb->insert(self::topics_table(), [
            'slug' => $topic['slug'], 'title' => $topic['title'], 'source' => $topic['source'],
            'description' => $topic['description'], 'page_url' => '', 'status' => 'draft',
            'sort_order' => 0, 'created_at' => self::now(), 'updated_at' => self::now(),
        ]));
        return (int) $wpdb->insert_id;
    }

    public static function update_topic($id, array $fields) {
        global $wpdb;
        $allowed = array_intersect_key($fields, array_flip(['title', 'source', 'description', 'page_url', 'status', 'access', 'sort_order']));
        $allowed['updated_at'] = self::now();
        self::check($wpdb->update(self::topics_table(), $allowed, ['id' => (int) $id]));
    }

    public static function delete_topic($id) {
        global $wpdb;
        self::check($wpdb->delete(self::questions_table(), ['topic_id' => (int) $id]));
        self::check($wpdb->delete(self::topics_table(), ['id' => (int) $id]));
    }

    /* ---------- questions ---------- */

    /** Questions of a topic in display order, decoded. Keys are question IDs. */
    public static function get_questions($topic_id) {
        global $wpdb;
        $q = self::questions_table();
        $rows = $wpdb->get_results($wpdb->prepare(
            "SELECT uid, payload FROM $q WHERE topic_id = %d ORDER BY position ASC, id ASC", $topic_id), ARRAY_A);
        $out = [];
        foreach ($rows as $row) {
            $data = json_decode($row['payload'], true);
            if (is_array($data)) { $out[$row['uid']] = $data; }
        }
        return $out;
    }

    public static function get_question($topic_id, $uid) {
        global $wpdb;
        $q = self::questions_table();
        $payload = $wpdb->get_var($wpdb->prepare(
            "SELECT payload FROM $q WHERE topic_id = %d AND uid = %s", $topic_id, $uid));
        $data = $payload ? json_decode($payload, true) : null;
        return is_array($data) ? $data : null;
    }

    public static function max_position($topic_id) {
        global $wpdb;
        $q = self::questions_table();
        return (int) $wpdb->get_var($wpdb->prepare("SELECT COALESCE(MAX(position), 0) FROM $q WHERE topic_id = %d", $topic_id));
    }

    public static function insert_question($topic_id, array $question, $position) {
        global $wpdb;
        self::check($wpdb->insert(self::questions_table(), [
            'topic_id' => (int) $topic_id, 'uid' => $question['id'], 'position' => (int) $position,
            'difficulty' => $question['difficulty'], 'section' => $question['section'],
            'payload' => self::encode($question), 'created_at' => self::now(), 'updated_at' => self::now(),
        ]));
    }

    public static function update_question($topic_id, array $question, $position = null) {
        global $wpdb;
        $fields = ['difficulty' => $question['difficulty'], 'section' => $question['section'],
                   'payload' => self::encode($question), 'updated_at' => self::now()];
        if ($position !== null) { $fields['position'] = (int) $position; }
        self::check($wpdb->update(self::questions_table(), $fields, ['topic_id' => (int) $topic_id, 'uid' => $question['id']]));
    }

    public static function delete_question($topic_id, $uid) {
        global $wpdb;
        self::check($wpdb->delete(self::questions_table(), ['topic_id' => (int) $topic_id, 'uid' => $uid]));
    }

    public static function encode($data) {
        $json = wp_json_encode($data, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
        if ($json === false) { throw new RuntimeException('Could not encode question data.'); }
        return $json;
    }

    public static function transaction(callable $fn) {
        global $wpdb;
        $wpdb->query('START TRANSACTION');
        try {
            $result = $fn();
            $wpdb->query('COMMIT');
            return $result;
        } catch (Throwable $e) {
            $wpdb->query('ROLLBACK');
            throw $e;
        }
    }
}
