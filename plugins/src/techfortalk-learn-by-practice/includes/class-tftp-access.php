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
