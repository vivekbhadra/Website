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
        $questions = array_map(['TFTP_Rest', 'public_question'], array_values(TFTP_Store::get_questions((int) $t['id'])));
        if (!$questions) {
            return $admin ? self::notice('Learn by Practice: the topic "' . $t['title'] . '" has no questions yet.') : '';
        }

        wp_enqueue_style('tftp-practice');
        wp_enqueue_script('tftp-practice');
        $config = [
            'topic' => TFTP_Rest::public_topic($t),
            'questions' => $questions,
            'checkUrl' => rest_url(TFTP_Rest::NS . '/topics/' . $t['slug'] . '/check'),
            'indexUrl' => home_url('/' . self::PARENT_PATH . '/'),
        ];
        // Draft previews need cookie authentication; published topics stay cacheable for everyone else.
        if ($t['status'] !== 'published') { $config['nonce'] = wp_create_nonce('wp_rest'); }
        $json = wp_json_encode($config, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_HEX_TAG | JSON_HEX_AMP);

        $counts = ['Easy' => 0, 'Medium' => 0, 'Hard' => 0];
        foreach ($questions as $q) { $counts[$q['difficulty']]++; }

        ob_start(); ?>
<div class="tftp tftp-app" data-tftp-app>
  <?php if ($t['status'] !== 'published') : ?>
  <p class="tftp-draft">Draft preview: only administrators can see this topic. Publish it on the Learn by Practice admin page.</p>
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

    public static function topics() {
        $topics = array_filter(TFTP_Store::list_topics(true), function ($t) { return $t['total'] > 0; });
        wp_enqueue_style('tftp-practice');
        if (!$topics) { return self::notice('Practice topics are on their way. Please check back soon.'); }
        ob_start(); ?>
<div class="tftp tftp-index">
  <?php foreach ($topics as $t) : ?>
  <div class="tftp-card">
    <?php if ($t['source'] !== '') : ?><span class="tftp-card-source"><?php echo esc_html($t['source']); ?></span><?php endif; ?>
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
