<?php
if (!defined('ABSPATH')) { exit; }

/**
 * Who may practise a topic.
 *
 * "everyone"     anyone can see the questions.
 * "subscribers"  only free (or paid) newsletter subscribers of this site, as
 *                recognised by Jetpack, plus administrators.
 *
 * Jetpack's own "Subscribers only" setting exists for posts but not for pages,
 * so the plugin asks Jetpack's subscription service directly, using the same
 * check Jetpack applies to subscriber-only posts. If Jetpack's subscription
 * service is not available, subscriber-only topics stay locked (fail closed)
 * and the admin page shows a warning.
 */
final class TFTP_Access {
    const EVERYONE = 'everyone';
    const SUBSCRIBERS = 'subscribers';
    const LEVELS = [self::EVERYONE, self::SUBSCRIBERS];

    /** Per-request cache of the subscriber check. */
    private static $is_subscriber = null;

    public static function is_gated(array $topic) {
        return isset($topic['access']) && $topic['access'] === self::SUBSCRIBERS;
    }

    /** Whether Jetpack's subscription service can be used on this site. */
    public static function jetpack_available() {
        if (!class_exists('Jetpack_Memberships') || !defined('JETPACK__PLUGIN_DIR')) { return false; }
        $include = JETPACK__PLUGIN_DIR . 'extensions/blocks/premium-content/_inc/subscription-service/include.php';
        if (!function_exists('\Automattic\Jetpack\Extensions\Premium_Content\subscription_service')) {
            if (!is_readable($include)) { return false; }
            require_once $include;
        }
        return function_exists('\Automattic\Jetpack\Extensions\Premium_Content\subscription_service');
    }

    /** Whether the subscribe form can be shown (Jetpack's Subscribe block is registered). */
    public static function subscribe_block_available() {
        return class_exists('WP_Block_Type_Registry')
            && WP_Block_Type_Registry::get_instance()->is_registered('jetpack/subscriptions');
    }

    /** Whether the current visitor is an active subscriber, according to Jetpack. */
    public static function visitor_is_subscriber() {
        if (self::$is_subscriber !== null) { return self::$is_subscriber; }
        $result = false;
        if (self::jetpack_available()) {
            try {
                $service = \Automattic\Jetpack\Extensions\Premium_Content\subscription_service();
                $plan_ids = is_callable(['Jetpack_Memberships', 'get_all_newsletter_plan_ids'])
                    ? (array) Jetpack_Memberships::get_all_newsletter_plan_ids() : [];
                if (is_object($service) && is_callable([$service, 'visitor_has_subscription_access'])) {
                    $result = (bool) $service->visitor_has_subscription_access($plan_ids, self::SUBSCRIBERS, 0);
                } elseif (is_object($service) && is_callable([$service, 'visitor_can_view_content'])) {
                    $result = (bool) $service->visitor_can_view_content($plan_ids, self::SUBSCRIBERS, 0);
                } elseif (is_callable(['Jetpack_Memberships', 'is_current_user_subscribed'])) {
                    $result = (bool) Jetpack_Memberships::is_current_user_subscribed();
                }
            } catch (Throwable $e) {
                $result = false;
            }
        }
        self::$is_subscriber = $result;
        return $result;
    }

    /** How many questions a visitor who is not subscribed can try, by difficulty, in the order shown. */
    const PREVIEW = ['Easy' => 2, 'Medium' => 2, 'Hard' => 1];

    /**
     * The free sample of a subscriber-only topic: the first questions of each
     * difficulty in bank order (see PREVIEW), shown easiest first. If a level
     * has too few questions, the rest are filled from the other levels, so the
     * sample always has PREVIEW's total size (or the whole topic, if smaller).
     * The choice is deterministic, so the page and the REST API agree on it.
     */
    public static function preview_questions(array $questions) {
        $questions = array_values($questions);
        $want = array_sum(self::PREVIEW);
        $taken = [];
        foreach (self::PREVIEW as $level => $n) {
            foreach ($questions as $i => $q) {
                if ($n <= 0) { break; }
                if ($q['difficulty'] === $level && !isset($taken[$i])) { $taken[$i] = true; $n--; }
            }
        }
        foreach ($questions as $i => $q) {
            if (count($taken) >= $want) { break; }
            $taken[$i] = true;
        }
        // Easiest first; within a level, bank order (the index breaks ties, since usort is not stable before PHP 8).
        $rank = array_flip(array_keys(self::PREVIEW));
        $keys = array_keys($taken);
        usort($keys, function ($a, $b) use ($rank, $questions) {
            $ra = isset($rank[$questions[$a]['difficulty']]) ? $rank[$questions[$a]['difficulty']] : 99;
            $rb = isset($rank[$questions[$b]['difficulty']]) ? $rank[$questions[$b]['difficulty']] : 99;
            return $ra !== $rb ? $ra - $rb : $a - $b;
        });
        return array_map(function ($i) use ($questions) { return $questions[$i]; }, $keys);
    }

    /** Whether a question is part of the free sample of its topic. */
    public static function in_preview(array $questions, $id) {
        foreach (self::preview_questions($questions) as $q) { if ($q['id'] === $id) { return true; } }
        return false;
    }

    /** How long an access pass from a topic page stays valid. */
    const GRANT_TTL = 43200; // 12 hours

    /**
     * A signed pass that the topic page gives a visitor it has let in, so that
     * answer checks from that page are accepted even if the subscriber check
     * gives a different result inside a REST request. Only pages that are
     * never cached carry a pass (gated topics send no-store headers).
     */
    public static function grant($slug) {
        $expires = time() + self::GRANT_TTL;
        return $expires . '.' . hash_hmac('sha256', 'tftp-grant|' . $slug . '|' . $expires, wp_salt('auth'));
    }

    /** Whether a pass from grant() is genuine, unexpired and for this topic. */
    public static function grant_valid($slug, $grant) {
        if (!is_string($grant) || !preg_match('/^([0-9]{1,12})\.([a-f0-9]{64})$/D', $grant, $m)) { return false; }
        if ((int) $m[1] < time() || (int) $m[1] > time() + self::GRANT_TTL + 300) { return false; }
        return hash_equals(hash_hmac('sha256', 'tftp-grant|' . $slug . '|' . $m[1], wp_salt('auth')), $m[2]);
    }

    /** Whether the current visitor may see and answer this topic's questions. */
    public static function can_practise(array $topic) {
        if (!self::is_gated($topic)) { return true; }
        if (current_user_can('manage_options')) { return true; }
        return self::visitor_is_subscriber();
    }

    /** Jetpack's Subscribe form and "Already a subscriber?" login link, rendered as blocks. */
    public static function subscribe_form_html() {
        if (!self::subscribe_block_available()) { return ''; }
        $blocks = '<!-- wp:jetpack/subscriptions {"className":"is-style-compact"} /-->';
        if (WP_Block_Type_Registry::get_instance()->is_registered('jetpack/subscriber-login')) {
            $blocks .= '<!-- wp:jetpack/subscriber-login {"logInLabel":"Already a subscriber? Log in"} /-->';
        }
        return do_blocks($blocks);
    }
}
