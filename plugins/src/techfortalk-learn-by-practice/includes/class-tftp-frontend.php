<?php
if (!defined('ABSPATH')) { exit; }

/**
 * Shortcodes:
 *   [techfortalk_practice topic="slug"]   the interactive practice set for one topic
 *   [techfortalk_practice_topics]         an index of all published topics
 */
final class TFTP_Frontend {
    const PARENT_PATH = 'learn-by-practice';

    public static function register() {
        wp_register_style('tftp-practice', plugins_url('assets/practice.css', TFTP_FILE), [], TFTP_VERSION);
        wp_register_script('tftp-practice', plugins_url('assets/practice.js', TFTP_FILE), [], TFTP_VERSION, true);
        add_shortcode('techfortalk_practice', [__CLASS__, 'practice']);
        add_shortcode('techfortalk_practice_topics', [__CLASS__, 'topics']);
        add_action('wp_enqueue_scripts', [__CLASS__, 'maybe_enqueue_style']);
        add_action('template_redirect', [__CLASS__, 'no_cache_for_gated_topics']);
    }

    /**
     * A subscriber-only topic page looks different for subscribers and for
     * everyone else, so it must never be stored in a page cache. Runs before
     * any output, so the headers can still be sent.
     */
    public static function no_cache_for_gated_topics() {
        $post = get_post();
        if (!$post || !is_singular() || !has_shortcode($post->post_content, 'techfortalk_practice')) { return; }
        if (!preg_match_all('/' . get_shortcode_regex(['techfortalk_practice']) . '/', $post->post_content, $m, PREG_SET_ORDER)) { return; }
        foreach ($m as $match) {
            $atts = shortcode_parse_atts($match[3]);
            $slug = is_array($atts) && isset($atts['topic']) ? sanitize_title($atts['topic']) : '';
            $t = $slug !== '' ? TFTP_Store::get_topic($slug) : null;
            if ($t && TFTP_Access::is_gated($t)) {
                if (!defined('DONOTCACHEPAGE')) { define('DONOTCACHEPAGE', true); }
                nocache_headers();
                // Also forbid storing the response at all, including in shared caches and CDNs.
                header('Cache-Control: no-cache, must-revalidate, max-age=0, no-store, private');
                return;
            }
        }
    }

    /** Load the stylesheet in the head when the page uses a shortcode, so nothing flashes unstyled. */
    public static function maybe_enqueue_style() {
        $post = get_post();
        if ($post && (has_shortcode($post->post_content, 'techfortalk_practice')
                      || has_shortcode($post->post_content, 'techfortalk_practice_topics'))) {
            wp_enqueue_style('tftp-practice');
        }
    }

    public static function topic_url(array $t) {
        return $t['page_url'] !== '' ? $t['page_url'] : home_url('/' . self::PARENT_PATH . '/' . $t['slug'] . '/');
    }

    private static function notice($text) {
        return '<div class="tftp tftp-notice"><p>' . esc_html($text) . '</p></div>';
    }

    public static function practice($atts) {
        $atts = shortcode_atts(['topic' => ''], $atts, 'techfortalk_practice');
        $slug = sanitize_title($atts['topic']);
        $t = $slug !== '' ? TFTP_Store::get_topic($slug) : null;
        $admin = current_user_can('manage_options');
        if (!$t) {
            return $admin ? self::notice('Learn by Practice: no topic with the slug "' . $slug . '". Upload it on the Learn by Practice admin page.') : '';
        }
        if ($t['status'] !== 'published' && !$admin) {
            return self::notice('This practice set is not available yet. Please check back soon.');
        }
        $all = TFTP_Store::get_questions((int) $t['id']);
        if (!$all) {
            return $admin ? self::notice('Learn by Practice: the topic "' . $t['title'] . '" has no questions yet.') : '';
        }
        if (!TFTP_Access::can_practise($t)) {
            wp_enqueue_style('tftp-practice');
            return self::gate($t, $all);
        }
        $questions = array_map(['TFTP_Rest', 'public_question'], array_values($all));

        wp_enqueue_style('tftp-practice');
        wp_enqueue_script('tftp-practice');
        $config = [
            'topic' => TFTP_Rest::public_topic($t),
            'questions' => $questions,
            'checkUrl' => rest_url(TFTP_Rest::NS . '/topics/' . $t['slug'] . '/check'),
            'indexUrl' => home_url('/' . self::PARENT_PATH . '/'),
        ];
        // Draft previews and signed-in visitors on subscriber-only topics need cookie authentication
        // for the REST API. Published, open topics carry no nonce, so their pages stay cacheable.
        if ($t['status'] !== 'published' || (TFTP_Access::is_gated($t) && is_user_logged_in())) {
            $config['nonce'] = wp_create_nonce('wp_rest');
        }
        $json = wp_json_encode($config, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_HEX_TAG | JSON_HEX_AMP);

        $counts = ['Easy' => 0, 'Medium' => 0, 'Hard' => 0];
        foreach ($questions as $q) { $counts[$q['difficulty']]++; }

        ob_start(); ?>
<div class="tftp tftp-app" data-tftp-app>
  <?php if ($t['status'] !== 'published') : ?>
  <p class="tftp-draft">Draft preview: only administrators can see this topic. Publish it on the Learn by Practice admin page.</p>
  <?php elseif (TFTP_Access::is_gated($t) && $admin && !TFTP_Access::visitor_is_subscriber()) : ?>
  <p class="tftp-draft">Administrator view: visitors must be subscribed to see these questions.</p>
  <?php endif; ?>
  <header class="tftp-hero">
    <p class="tftp-kicker">Learn by Practice<?php echo $t['source'] !== '' ? ' &middot; ' . esc_html($t['source']) : ''; ?></p>
    <h2 class="tftp-title"><?php echo esc_html($t['title']); ?></h2>
    <?php if ($t['description'] !== '') : ?><p class="tftp-desc"><?php echo esc_html($t['description']); ?></p><?php endif; ?>
    <p class="tftp-meta"><?php echo esc_html(sprintf('%d questions: %d easy, %d medium, %d hard',
        count($questions), $counts['Easy'], $counts['Medium'], $counts['Hard'])); ?></p>
  </header>
  <noscript><p class="tftp-noscript">Please enable JavaScript to answer the practice questions.</p></noscript>
  <script type="application/json" class="tftp-data"><?php echo $json; // phpcs:ignore WordPress.Security.EscapeOutput -- JSON with HEX_TAG ?></script>
</div>
<?php
        return ob_get_clean();
    }

    /** What a visitor who is not subscribed sees on a subscriber-only topic. */
    private static function gate(array $t, array $questions) {
        $counts = ['Easy' => 0, 'Medium' => 0, 'Hard' => 0];
        foreach ($questions as $q) { if (isset($counts[$q['difficulty']])) { $counts[$q['difficulty']]++; } }
        $form = TFTP_Access::subscribe_form_html();
        ob_start(); ?>
<div class="tftp tftp-app tftp-gated">
  <header class="tftp-hero">
    <p class="tftp-kicker">Learn by Practice<?php echo $t['source'] !== '' ? ' &middot; ' . esc_html($t['source']) : ''; ?></p>
    <h2 class="tftp-title"><?php echo esc_html($t['title']); ?></h2>
    <?php if ($t['description'] !== '') : ?><p class="tftp-desc"><?php echo esc_html($t['description']); ?></p><?php endif; ?>
    <p class="tftp-meta"><?php echo esc_html(sprintf('%d questions: %d easy, %d medium, %d hard',
        count($questions), $counts['Easy'], $counts['Medium'], $counts['Hard'])); ?></p>
  </header>
  <div class="tftp-body">
    <div class="tftp-gate">
      <p class="tftp-gate-badge">Free for subscribers</p>
      <h3 class="tftp-gate-title">Subscribe for free to start practising</h3>
      <p class="tftp-gate-text">Enter your email address to unlock all <?php echo (int) count($questions); ?> questions in this topic, with an explanation after every answer. It is free, and you can unsubscribe at any time.</p>
      <?php if ($form !== '') : ?>
      <div class="tftp-gate-form"><?php echo $form; // phpcs:ignore WordPress.Security.EscapeOutput -- rendered by Jetpack's own blocks ?></div>
      <?php else : ?>
      <p class="tftp-gate-text"><strong>Subscriptions are not available right now. Please try again later.</strong></p>
      <?php endif; ?>
    </div>
  </div>
</div>
<?php
        return ob_get_clean();
    }

    public static function topics() {
        $topics = array_filter(TFTP_Store::list_topics(true), function ($t) { return $t['total'] > 0; });
        wp_enqueue_style('tftp-practice');
        if (!$topics) { return self::notice('Practice topics are on their way. Please check back soon.'); }
        ob_start(); ?>
<div class="tftp tftp-index">
  <?php foreach ($topics as $t) : ?>
  <div class="tftp-card">
    <?php if ($t['source'] !== '') : ?><span class="tftp-card-source"><?php echo esc_html($t['source']); ?></span><?php endif; ?>
    <?php if (TFTP_Access::is_gated($t)) : ?><span class="tftp-card-free">Free for subscribers</span><?php endif; ?>
    <h3 class="tftp-card-title"><?php echo esc_html($t['title']); ?></h3>
    <?php if ($t['description'] !== '') : ?><p class="tftp-card-desc"><?php echo esc_html($t['description']); ?></p><?php endif; ?>
    <p class="tftp-card-meta">
      <span><?php echo esc_html($t['total'] . ' questions'); ?></span>
      <span class="tftp-pill tftp-easy"><?php echo (int) $t['easy']; ?> easy</span>
      <span class="tftp-pill tftp-medium"><?php echo (int) $t['medium']; ?> medium</span>
      <span class="tftp-pill tftp-hard"><?php echo (int) $t['hard']; ?> hard</span>
    </p>
    <a class="tftp-card-btn" href="<?php echo esc_url(self::topic_url($t)); ?>" target="_blank" rel="noopener">Start practising<span class="tftp-arrow" aria-hidden="true">&rarr;</span><span class="screen-reader-text"> <?php echo esc_html($t['title']); ?> (opens in a new tab)</span></a>
  </div>
  <?php endforeach; ?>
</div>
<?php
        return ob_get_clean();
    }
}
