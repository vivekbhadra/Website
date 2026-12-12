<?php
if (!defined('ABSPATH')) { exit; }

/**
 * Admin page (Learn by Practice in the dashboard menu).
 *
 * Every change goes through admin-post.php with a nonce and the manage_options
 * capability. Uploads are two-step: the file is validated and a preview of the
 * changes is shown; nothing is written until the admin confirms.
 */
final class TFTP_Admin {
    const SLUG = 'tft-practice';
    const CAP = 'manage_options';
    const PENDING_TTL = 1800; // seconds a previewed upload stays available for confirmation

    public static function init() {
        add_action('admin_menu', [__CLASS__, 'menu']);
        foreach (['upload', 'confirm', 'cancel', 'save_topic', 'delete_topic', 'export', 'settings'] as $a) {
            add_action('admin_post_tftp_' . $a, [__CLASS__, 'handle_' . $a]);
        }
        add_filter('plugin_action_links_' . plugin_basename(TFTP_FILE), function ($links) {
            array_unshift($links, '<a href="' . esc_url(self::url()) . '">Manage</a>');
            return $links;
        });
    }

    public static function menu() {
        add_menu_page('Learn by Practice', 'Learn by Practice', self::CAP, self::SLUG,
                      [__CLASS__, 'render'], 'dashicons-welcome-learn-more', 58);
    }

    private static function url(array $args = []) {
        return add_query_arg(array_merge(['page' => self::SLUG], $args), admin_url('admin.php'));
    }

    private static function guard($action) {
        if (!current_user_can(self::CAP)) { wp_die('You are not allowed to do this.', 403); }
        check_admin_referer('tftp_' . $action);
    }

    /* ---------- notices (kept per user for one page load) ---------- */

    private static function flash($type, $message, array $details = []) {
        set_transient('tftp_notice_' . get_current_user_id(), compact('type', 'message', 'details'), 120);
    }

    private static function redirect(array $args = []) {
        wp_safe_redirect(self::url($args));
        exit;
    }

    private static function show_notice() {
        $key = 'tftp_notice_' . get_current_user_id();
        $n = get_transient($key);
        if (!$n) { return; }
        delete_transient($key);
        echo '<div class="notice notice-' . esc_attr($n['type']) . ' is-dismissible"><p>' . esc_html($n['message']) . '</p>';
        if ($n['details']) {
            echo '<ul class="tftp-errors">';
            foreach (array_slice($n['details'], 0, 100) as $d) { echo '<li>' . esc_html($d) . '</li>'; }
            if (count($n['details']) > 100) { echo '<li>' . esc_html((count($n['details']) - 100) . ' more problems not shown.') . '</li>'; }
            echo '</ul>';
        }
        echo '</div>';
    }

    /* ---------- pending uploads ---------- */

    private static function pending_key($token) {
        return 'tftp_pending_' . get_current_user_id() . '_' . $token;
    }

    private static function get_pending($token) {
        if (!is_string($token) || !preg_match('/^[a-zA-Z0-9]{20}$/', $token)) { return null; }
        $p = get_transient(self::pending_key($token));
        return is_array($p) ? $p : null;
    }

    /* ---------- handlers ---------- */

    public static function handle_upload() {
        self::guard('upload');
        $mode = isset($_POST['mode']) ? sanitize_key(wp_unslash($_POST['mode'])) : '';
        $target = isset($_POST['target']) ? sanitize_title(wp_unslash($_POST['target'])) : '';
        $file = $_FILES['file'] ?? null;
        if (!$file || !isset($file['error']) || is_array($file['error'])) {
            self::flash('error', 'Choose a JSON file to upload.'); self::redirect();
        }
        if ($file['error'] !== UPLOAD_ERR_OK) {
            $msg = in_array($file['error'], [UPLOAD_ERR_INI_SIZE, UPLOAD_ERR_FORM_SIZE], true)
                 ? 'The file is too large for this server.' : ($file['error'] === UPLOAD_ERR_NO_FILE ? 'Choose a JSON file to upload.' : 'The upload failed (error ' . (int) $file['error'] . ').');
            self::flash('error', $msg); self::redirect();
        }
        if ($file['size'] > TFTP_Importer::MAX_BYTES) { self::flash('error', 'The file is larger than 2 MB.'); self::redirect(); }
        $json = file_get_contents($file['tmp_name']);
        if ($json === false) { self::flash('error', 'The uploaded file could not be read.'); self::redirect(); }

        $parsed = TFTP_Importer::parse($json);
        $plan = TFTP_Importer::plan($parsed, $mode, $target);
        if ($plan['errors']) {
            self::flash('error', 'Nothing was imported. Fix these problems in the file and upload it again:', $plan['errors']);
            self::redirect();
        }
        $token = wp_generate_password(20, false, false);
        set_transient(self::pending_key($token), ['parsed' => $parsed, 'mode' => $mode, 'target' => $target,
                                                  'filename' => sanitize_file_name($file['name'])], self::PENDING_TTL);
        self::redirect(['preview' => $token]);
    }

    public static function handle_confirm() {
        self::guard('confirm');
        $token = isset($_POST['token']) ? sanitize_text_field(wp_unslash($_POST['token'])) : '';
        $p = self::get_pending($token);
        if (!$p) { self::flash('error', 'This upload has expired. Please upload the file again.'); self::redirect(); }
        delete_transient(self::pending_key($token));
        // Re-plan against the current database, in case it changed since the preview.
        $plan = TFTP_Importer::plan($p['parsed'], $p['mode'], $p['target']);
        if ($plan['errors']) { self::flash('error', 'Nothing was imported:', $plan['errors']); self::redirect(); }
        try {
            $topic_id = TFTP_Importer::apply($plan);
        } catch (Throwable $e) {
            self::flash('error', 'Nothing was imported, because the database reported an error: ' . $e->getMessage());
            self::redirect();
        }
        $parts = [];
        foreach (['add' => 'added', 'update' => 'updated', 'remove' => 'removed', 'unchanged' => 'unchanged'] as $k => $label) {
            if ($plan[$k]) { $parts[] = count($plan[$k]) . ' ' . $label; }
        }
        $topic = TFTP_Store::get_topic_by_id($topic_id);
        $msg = 'Imported into "' . $topic['title'] . '": ' . implode(', ', $parts) . '.';
        if ($topic['status'] !== 'published') { $msg .= ' The topic is a draft: publish it below when you are ready.'; }
        self::flash('success', $msg);
        self::redirect(['edit' => $topic_id]);
    }

    public static function handle_cancel() {
        self::guard('confirm');
        $token = isset($_POST['token']) ? sanitize_text_field(wp_unslash($_POST['token'])) : '';
        if (self::get_pending($token)) { delete_transient(self::pending_key($token)); }
        self::flash('info', 'Upload cancelled. Nothing was changed.');
        self::redirect();
    }

    public static function handle_save_topic() {
        self::guard('save_topic');
        $id = isset($_POST['topic_id']) ? (int) $_POST['topic_id'] : 0;
        $t = TFTP_Store::get_topic_by_id($id);
        if (!$t) { self::flash('error', 'That topic no longer exists.'); self::redirect(); }
        $raw = [
            'slug' => $t['slug'],
            'title' => isset($_POST['title']) ? wp_unslash($_POST['title']) : '',
            'source' => isset($_POST['source']) ? wp_unslash($_POST['source']) : '',
            'description' => isset($_POST['description']) ? wp_unslash($_POST['description']) : '',
        ];
        $errors = [];
        $clean = TFTP_Importer::validate_topic($raw, $errors);
        $page_url = isset($_POST['page_url']) ? esc_url_raw(trim(wp_unslash($_POST['page_url'])), ['http', 'https']) : '';
        if (isset($_POST['page_url']) && trim(wp_unslash($_POST['page_url'])) !== '' && $page_url === '') {
            $errors[] = 'Page URL must start with http:// or https://.';
        }
        if (strlen($page_url) > 500) { $errors[] = 'Page URL is too long.'; }
        $status = (isset($_POST['status']) && $_POST['status'] === 'published') ? 'published' : 'draft';
        $access = (isset($_POST['access']) && $_POST['access'] === TFTP_Access::SUBSCRIBERS) ? TFTP_Access::SUBSCRIBERS : TFTP_Access::EVERYONE;
        $sort = isset($_POST['sort_order']) ? max(-9999, min(9999, (int) $_POST['sort_order'])) : 0;
        if ($errors) { self::flash('error', 'The topic was not saved:', $errors); self::redirect(['edit' => $id]); }
        try {
            TFTP_Store::update_topic($id, ['title' => $clean['title'], 'source' => $clean['source'],
                'description' => $clean['description'], 'page_url' => $page_url, 'status' => $status, 'access' => $access, 'sort_order' => $sort]);
        } catch (Throwable $e) {
            self::flash('error', 'The topic was not saved: ' . $e->getMessage()); self::redirect(['edit' => $id]);
        }
        $msg = 'Topic saved' . ($status === 'published' ? ' and published' : ' as a draft')
             . ($access === TFTP_Access::SUBSCRIBERS ? ', free for subscribers only.' : ', open to everyone.');
        if ($access === TFTP_Access::SUBSCRIBERS && (!TFTP_Access::jetpack_available() || !TFTP_Access::subscribe_block_available())) {
            self::flash('warning', $msg . ' Jetpack subscriptions are not available on this site, so visitors cannot subscribe and the topic stays locked for them.');
        } else {
            self::flash('success', $msg);
        }
        self::redirect(['edit' => $id]);
    }

    public static function handle_delete_topic() {
        self::guard('delete_topic');
        $id = isset($_POST['topic_id']) ? (int) $_POST['topic_id'] : 0;
        $t = TFTP_Store::get_topic_by_id($id);
        if (!$t) { self::flash('error', 'That topic no longer exists.'); self::redirect(); }
        $confirm = isset($_POST['confirm_slug']) ? trim(wp_unslash($_POST['confirm_slug'])) : '';
        if ($confirm !== $t['slug']) {
            self::flash('error', 'The topic was not deleted: type its slug exactly to confirm.'); self::redirect(['edit' => $id]);
        }
        try {
            TFTP_Store::transaction(function () use ($id) { TFTP_Store::delete_topic($id); });
        } catch (Throwable $e) {
            self::flash('error', 'The topic was not deleted: ' . $e->getMessage()); self::redirect(['edit' => $id]);
        }
        self::flash('success', 'Deleted "' . $t['title'] . '" and its questions.');
        self::redirect();
    }

    public static function handle_export() {
        if (!current_user_can(self::CAP)) { wp_die('You are not allowed to do this.', 403); }
        check_admin_referer('tftp_export');
        $id = isset($_GET['topic_id']) ? (int) $_GET['topic_id'] : 0;
        $data = TFTP_Importer::export($id);
        if (!$data) { wp_die('Topic not found.', 404); }
        $json = wp_json_encode($data, JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
        nocache_headers();
        header('Content-Type: application/json; charset=utf-8');
        header('Content-Disposition: attachment; filename="' . $data['topic']['slug'] . '-' . gmdate('Ymd') . '.json"');
        header('X-Content-Type-Options: nosniff');
        echo $json . "\n";
        exit;
    }

    public static function handle_settings() {
        self::guard('settings');
        update_option('tftp_delete_data_on_uninstall', !empty($_POST['delete_data']) ? '1' : '0', false);
        self::flash('success', 'Settings saved.');
        self::redirect();
    }

    /* ---------- screens ---------- */

    public static function render() {
        if (!current_user_can(self::CAP)) { return; }
        echo '<div class="wrap tftp-admin">';
        self::styles();
        echo '<h1 class="wp-heading-inline">Learn by Practice</h1><hr class="wp-header-end">';
        self::show_notice();
        self::jetpack_warning();
        $preview = isset($_GET['preview']) ? sanitize_text_field(wp_unslash($_GET['preview'])) : '';
        $edit = isset($_GET['edit']) ? (int) $_GET['edit'] : 0;
        if ($preview !== '') {
            self::render_preview($preview);
        } elseif ($edit) {
            self::render_edit($edit);
        } else {
            self::render_main();
        }
        echo '</div>';
    }

    /** Warn when a subscriber-only topic exists but Jetpack cannot check subscriptions. */
    private static function jetpack_warning() {
        $gated = array_filter(TFTP_Store::list_topics(false), ['TFTP_Access', 'is_gated']);
        if (!$gated || (TFTP_Access::jetpack_available() && TFTP_Access::subscribe_block_available())) { return; }
        echo '<div class="notice notice-warning"><p>' . esc_html(count($gated) . ' topic(s) are set to "Free subscribers only", but Jetpack subscriptions are not available on this site. Those topics stay locked for visitors until Jetpack Newsletter is active, or until you set them to "Everyone".') . '</p></div>';
    }

    private static function styles() { ?>
<style>
.tftp-admin .tftp-cards{display:flex;gap:12px;flex-wrap:wrap;margin:12px 0}
.tftp-admin .tftp-stat{background:#fff;border:1px solid #c3c4c7;border-radius:4px;padding:10px 16px;min-width:110px}
.tftp-admin .tftp-stat b{display:block;font-size:22px;line-height:1.3}
.tftp-admin .tftp-box{background:#fff;border:1px solid #c3c4c7;border-radius:4px;padding:4px 20px 16px;margin:16px 0;max-width:1100px}
.tftp-admin .tftp-status{display:inline-block;padding:1px 8px;border-radius:10px;font-size:12px}
.tftp-admin .tftp-status-published{background:#d1f2e0;color:#0a5b32}
.tftp-admin .tftp-status-draft{background:#f0f0f1;color:#50575e}
.tftp-admin .tftp-errors{list-style:disc;margin-left:20px;max-height:320px;overflow:auto}
.tftp-admin .tftp-ids{font-family:monospace;font-size:12px;color:#50575e;word-break:break-word}
.tftp-admin .tftp-danger{border-color:#d63638}
.tftp-admin code.tftp-sc{user-select:all}
.tftp-admin td.tftp-prompt{max-width:520px}
</style>
<?php }

    private static function status_badge($status) {
        return '<span class="tftp-status tftp-status-' . esc_attr($status) . '">' . esc_html(ucfirst($status)) . '</span>';
    }

    private static function render_main() {
        $topics = TFTP_Store::list_topics(false);
        $total = array_sum(array_column($topics, 'total'));
        $published = count(array_filter($topics, function ($t) { return $t['status'] === 'published'; }));
        ?>
<div class="tftp-cards">
  <div class="tftp-stat"><b><?php echo count($topics); ?></b>Topics</div>
  <div class="tftp-stat"><b><?php echo (int) $published; ?></b>Published</div>
  <div class="tftp-stat"><b><?php echo (int) $total; ?></b>Questions</div>
</div>

<h2>Topics</h2>
<?php if (!$topics) : ?>
<p>No topics yet. Upload a topic file below to create the first one.</p>
<?php else : ?>
<table class="widefat striped" style="max-width:1100px">
  <thead><tr><th>Topic</th><th>Status</th><th>Access</th><th>Questions</th><th>Easy / Medium / Hard</th><th>Page</th><th>Actions</th></tr></thead>
  <tbody>
  <?php foreach ($topics as $t) : ?>
    <tr>
      <td><strong><a href="<?php echo esc_url(self::url(['edit' => $t['id']])); ?>"><?php echo esc_html($t['title']); ?></a></strong>
          <br><span class="tftp-ids"><?php echo esc_html($t['slug']); ?><?php echo $t['source'] !== '' ? ' &middot; ' . esc_html($t['source']) : ''; ?></span></td>
      <td><?php echo self::status_badge($t['status']); ?></td>
      <td><?php echo TFTP_Access::is_gated($t) ? 'Free subscribers only' : 'Everyone'; ?></td>
      <td><?php echo (int) $t['total']; ?></td>
      <td><?php echo (int) $t['easy'] . ' / ' . (int) $t['medium'] . ' / ' . (int) $t['hard']; ?></td>
      <td><a href="<?php echo esc_url(TFTP_Frontend::topic_url($t)); ?>" target="_blank" rel="noopener">View</a></td>
      <td><a href="<?php echo esc_url(self::url(['edit' => $t['id']])); ?>">Edit</a> |
          <a href="<?php echo esc_url(wp_nonce_url(admin_url('admin-post.php?action=tftp_export&topic_id=' . (int) $t['id']), 'tftp_export')); ?>">Export JSON</a></td>
    </tr>
  <?php endforeach; ?>
  </tbody>
</table>
<?php endif; ?>

<div class="tftp-box">
  <h2>Upload questions</h2>
  <p>Upload a topic file (with topic details and questions), or a file with only questions to add to an existing topic.
     The file is checked first and you will see exactly what will change before anything is saved.</p>
  <form method="post" action="<?php echo esc_url(admin_url('admin-post.php')); ?>" enctype="multipart/form-data">
    <input type="hidden" name="action" value="tftp_upload">
    <?php wp_nonce_field('tftp_upload'); ?>
    <table class="form-table" role="presentation">
      <tr><th scope="row"><label for="tftp-file">JSON file</label></th>
          <td><input type="file" id="tftp-file" name="file" accept=".json,application/json" required>
              <p class="description">Maximum 2 MB.</p></td></tr>
      <tr><th scope="row"><label for="tftp-target">Topic</label></th>
          <td><select id="tftp-target" name="target">
                <option value="">Use the topic in the file (creates it if new)</option>
                <?php foreach ($topics as $t) : ?>
                <option value="<?php echo esc_attr($t['slug']); ?>">Add to: <?php echo esc_html($t['title']); ?></option>
                <?php endforeach; ?>
              </select>
              <p class="description">Choose a topic when the file contains only questions.</p></td></tr>
      <tr><th scope="row">Questions that already exist</th>
          <td><fieldset>
            <label><input type="radio" name="mode" value="add" checked> <strong>Add new only</strong>: skip questions whose ID is already in the topic</label><br>
            <label><input type="radio" name="mode" value="update"> <strong>Add and update</strong>: also overwrite questions with the same ID (use this to fix typos)</label><br>
            <label><input type="radio" name="mode" value="replace"> <strong>Replace all</strong>: make the topic match the file exactly; questions not in the file are removed</label>
          </fieldset></td></tr>
    </table>
    <?php submit_button('Check file', 'primary', 'submit', false); ?>
  </form>
</div>

<div class="tftp-box">
  <h2>Publishing</h2>
  <ol>
    <li>Create a page called <em>Learn by Practice</em> (slug <code>learn-by-practice</code>) containing <code class="tftp-sc">[techfortalk_practice_topics]</code>. It lists every published topic.</li>
    <li>For each topic, create a child page of it whose slug is the topic slug, containing <code class="tftp-sc">[techfortalk_practice topic="the-topic-slug"]</code>.
        If you use a different address, enter it as the topic's page URL.</li>
    <li>Publish the topic on its Edit screen. Drafts are visible only to administrators, so you can check the page first.</li>
  </ol>
</div>

<div class="tftp-box">
  <h2>Data safety</h2>
  <p>Topics and questions are stored in this site's database (tables <code><?php echo esc_html(TFTP_Store::topics_table()); ?></code> and
     <code><?php echo esc_html(TFTP_Store::questions_table()); ?></code>), so they are included in normal database backups.
     Use Export JSON for a file copy. Deactivating or updating the plugin never removes them.</p>
  <form method="post" action="<?php echo esc_url(admin_url('admin-post.php')); ?>">
    <input type="hidden" name="action" value="tftp_settings">
    <?php wp_nonce_field('tftp_settings'); ?>
    <label><input type="checkbox" name="delete_data" value="1" <?php checked(get_option('tftp_delete_data_on_uninstall', '0'), '1'); ?>>
      Delete all topics and questions when the plugin is <em>deleted</em> (off by default)</label>
    <?php submit_button('Save', 'secondary', 'submit', false, ['style' => 'margin-left:8px']); ?>
  </form>
</div>
<?php
    }

    private static function id_list($ids) {
        if (!$ids) { return ''; }
        $shown = array_slice($ids, 0, 60);
        return '<div class="tftp-ids">' . esc_html(implode(', ', $shown) . (count($ids) > 60 ? ', and ' . (count($ids) - 60) . ' more' : '')) . '</div>';
    }

    private static function render_preview($token) {
        $p = self::get_pending($token);
        if (!$p) {
            echo '<div class="notice notice-error"><p>This upload has expired or was already handled. Please upload the file again.</p></div>';
            echo '<p><a class="button" href="' . esc_url(self::url()) . '">Back</a></p>';
            return;
        }
        $plan = TFTP_Importer::plan($p['parsed'], $p['mode'], $p['target']);
        if ($plan['errors']) {
            echo '<div class="notice notice-error"><p>This upload can no longer be applied:</p><ul class="tftp-errors">';
            foreach ($plan['errors'] as $e) { echo '<li>' . esc_html($e) . '</li>'; }
            echo '</ul></div><p><a class="button" href="' . esc_url(self::url()) . '">Back</a></p>';
            return;
        }
        $modes = ['add' => 'Add new only', 'update' => 'Add and update', 'replace' => 'Replace all'];
        $t = $plan['topic'];
        $writes = count($plan['add']) + count($plan['update']) + count($plan['remove']) + count($plan['topic_changes']);
        ?>
<div class="tftp-box">
  <h2>Check the upload</h2>
  <p>File <code><?php echo esc_html($p['filename']); ?></code>: <?php echo count($p['parsed']['questions']); ?> valid questions.
     Mode: <strong><?php echo esc_html($modes[$p['mode']]); ?></strong>.</p>
  <p>Topic: <strong><?php echo esc_html($t['title']); ?></strong> (<code><?php echo esc_html($t['slug']); ?></code>)
     <?php echo $plan['topic_exists'] ? '' : ' <strong>will be created as a draft.</strong>'; ?>
     <?php if ($plan['topic_changes']) { echo ' Topic details that will change: ' . esc_html(implode(', ', $plan['topic_changes'])) . '.'; } ?></p>
  <div class="tftp-cards">
    <div class="tftp-stat"><b><?php echo count($plan['add']); ?></b>New</div>
    <div class="tftp-stat"><b><?php echo count($plan['update']); ?></b>Updated</div>
    <div class="tftp-stat"><b><?php echo count($plan['unchanged']); ?></b><?php echo $p['mode'] === 'add' ? 'Already present (skipped)' : 'Unchanged'; ?></div>
    <div class="tftp-stat <?php echo $plan['remove'] ? 'tftp-danger' : ''; ?>"><b><?php echo count($plan['remove']); ?></b>Removed</div>
  </div>
  <?php if ($plan['add']) { echo '<h3>New</h3>' . self::id_list($plan['add']); } ?>
  <?php if ($plan['update']) { echo '<h3>Updated</h3>' . self::id_list($plan['update']); } ?>
  <?php if ($plan['remove']) { echo '<h3>Removed</h3><p><strong>These questions are in the topic but not in the file, and will be deleted.</strong></p>' . self::id_list($plan['remove']); } ?>
  <div style="margin-top:20px">
    <?php if ($writes) : ?>
    <form method="post" action="<?php echo esc_url(admin_url('admin-post.php')); ?>" style="display:inline">
      <input type="hidden" name="action" value="tftp_confirm">
      <input type="hidden" name="token" value="<?php echo esc_attr($token); ?>">
      <?php wp_nonce_field('tftp_confirm'); ?>
      <?php submit_button('Confirm and save', 'primary', 'submit', false); ?>
    </form>
    <?php else : ?>
    <strong>There is nothing to change.</strong>
    <?php endif; ?>
    <form method="post" action="<?php echo esc_url(admin_url('admin-post.php')); ?>" style="display:inline;margin-left:8px">
      <input type="hidden" name="action" value="tftp_cancel">
      <input type="hidden" name="token" value="<?php echo esc_attr($token); ?>">
      <?php wp_nonce_field('tftp_confirm'); ?>
      <?php submit_button($writes ? 'Cancel' : 'Back', 'secondary', 'submit', false); ?>
    </form>
  </div>
</div>
<?php
    }

    private static function render_edit($id) {
        $t = TFTP_Store::get_topic_by_id($id);
        if (!$t) {
            echo '<div class="notice notice-error"><p>That topic no longer exists.</p></div><p><a class="button" href="' . esc_url(self::url()) . '">Back</a></p>';
            return;
        }
        $questions = TFTP_Store::get_questions($id);
        $post = admin_url('admin-post.php');
        ?>
<p><a href="<?php echo esc_url(self::url()); ?>">&larr; All topics</a></p>
<h2><?php echo esc_html($t['title']); ?> <?php echo self::status_badge($t['status']); ?></h2>
<p>Shortcode for the topic page: <code class="tftp-sc">[techfortalk_practice topic="<?php echo esc_html($t['slug']); ?>"]</code>
   &middot; <a href="<?php echo esc_url(TFTP_Frontend::topic_url($t)); ?>" target="_blank" rel="noopener">View page</a>
   &middot; <a href="<?php echo esc_url(wp_nonce_url(admin_url('admin-post.php?action=tftp_export&topic_id=' . (int) $t['id']), 'tftp_export')); ?>">Export JSON</a></p>

<div class="tftp-box">
  <form method="post" action="<?php echo esc_url($post); ?>">
    <input type="hidden" name="action" value="tftp_save_topic">
    <input type="hidden" name="topic_id" value="<?php echo (int) $t['id']; ?>">
    <?php wp_nonce_field('tftp_save_topic'); ?>
    <table class="form-table" role="presentation">
      <tr><th scope="row">Slug</th><td><code><?php echo esc_html($t['slug']); ?></code>
          <p class="description">The slug identifies the topic in uploads and shortcodes, so it cannot be changed.</p></td></tr>
      <tr><th scope="row"><label for="tftp-title">Title</label></th>
          <td><input class="regular-text" id="tftp-title" name="title" maxlength="200" required value="<?php echo esc_attr($t['title']); ?>"></td></tr>
      <tr><th scope="row"><label for="tftp-source">Source</label></th>
          <td><input class="regular-text" id="tftp-source" name="source" maxlength="200" value="<?php echo esc_attr($t['source']); ?>">
              <p class="description">Optional. A short label shown above the title, for example: Core C++. Leave empty for none.</p></td></tr>
      <tr><th scope="row"><label for="tftp-desc">Description</label></th>
          <td><textarea class="large-text" rows="3" id="tftp-desc" name="description" maxlength="2000"><?php echo esc_textarea($t['description']); ?></textarea></td></tr>
      <tr><th scope="row"><label for="tftp-url">Page URL</label></th>
          <td><input class="regular-text" type="url" id="tftp-url" name="page_url" value="<?php echo esc_attr($t['page_url']); ?>"
                     placeholder="<?php echo esc_attr(home_url('/learn-by-practice/' . $t['slug'] . '/')); ?>">
              <p class="description">Leave empty to use the address shown as a placeholder.</p></td></tr>
      <tr><th scope="row"><label for="tftp-status">Status</label></th>
          <td><select id="tftp-status" name="status">
                <option value="draft" <?php selected($t['status'], 'draft'); ?>>Draft (administrators only)</option>
                <option value="published" <?php selected($t['status'], 'published'); ?>>Published</option>
              </select></td></tr>
      <tr><th scope="row"><label for="tftp-access">Access</label></th>
          <td><select id="tftp-access" name="access">
                <option value="everyone" <?php selected(TFTP_Access::is_gated($t), false); ?>>Everyone</option>
                <option value="subscribers" <?php selected(TFTP_Access::is_gated($t), true); ?>>Free subscribers only</option>
              </select>
              <p class="description">With "Free subscribers only", visitors can try 5 free Easy questions, then see your Jetpack subscribe form. The difficulty and section filters are for subscribers only. The rest unlock once they are subscribed. Administrators always see every question.
              <?php if (!TFTP_Access::jetpack_available() || !TFTP_Access::subscribe_block_available()) : ?>
              <br><strong>Jetpack subscriptions are not available on this site, so this option would lock the topic for every visitor.</strong>
              <?php endif; ?></p></td></tr>
      <tr><th scope="row"><label for="tftp-sort">Order</label></th>
          <td><input type="number" class="small-text" id="tftp-sort" name="sort_order" min="-9999" max="9999" value="<?php echo (int) $t['sort_order']; ?>">
              <p class="description">Lower numbers appear first in the topic index.</p></td></tr>
    </table>
    <?php submit_button('Save topic', 'primary', 'submit', false); ?>
  </form>
</div>

<h2>Questions (<?php echo count($questions); ?>)</h2>
<p>To change questions, edit the source file and upload it with <em>Add and update</em> or <em>Replace all</em>.</p>
<table class="widefat striped" style="max-width:1100px">
  <thead><tr><th>#</th><th>ID</th><th>Section</th><th>Difficulty</th><th>Prompt</th><th>Answer</th></tr></thead>
  <tbody>
  <?php $n = 0; foreach ($questions as $q) : $n++; ?>
    <tr><td><?php echo (int) $n; ?></td><td><code><?php echo esc_html($q['id']); ?></code></td>
        <td><?php echo esc_html($q['section']); ?></td><td><?php echo esc_html($q['difficulty']); ?></td>
        <td class="tftp-prompt"><?php echo esc_html(wp_trim_words($q['prompt'], 24, '...')); ?></td>
        <td><?php echo esc_html($q['key']); ?></td></tr>
  <?php endforeach; ?>
  </tbody>
</table>

<div class="tftp-box tftp-danger">
  <h2>Delete topic</h2>
  <p>This permanently deletes the topic and its <?php echo count($questions); ?> questions. Export a copy first if you may need it again.</p>
  <form method="post" action="<?php echo esc_url($post); ?>">
    <input type="hidden" name="action" value="tftp_delete_topic">
    <input type="hidden" name="topic_id" value="<?php echo (int) $t['id']; ?>">
    <?php wp_nonce_field('tftp_delete_topic'); ?>
    <label>Type <code><?php echo esc_html($t['slug']); ?></code> to confirm:
      <input class="regular-text" name="confirm_slug" autocomplete="off"></label>
    <?php submit_button('Delete topic', 'delete', 'submit', false); ?>
  </form>
</div>
<?php
    }
}
