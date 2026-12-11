<?php
if (!defined('ABSPATH')) { exit; }

/**
 * Public REST API, namespace tft-practice/v1.
 *
 *   GET  /topics                  published topics with question counts
 *   GET  /topics/<slug>           a topic and its questions, without keys or solutions
 *   POST /topics/<slug>/check     {"id": "...", "choice": "A".."D"}  ->  {correct, key, solution}
 *
 * Draft topics are visible only to administrators (cookie auth with the
 * X-WP-Nonce header), so they can be previewed before publishing. On topics
 * set to "Free subscribers only", visitors who are not subscribers receive only
 * the free sample (TFTP_Access::preview_questions) and may check only those
 * questions; anything else answers 403.
 */
final class TFTP_Rest {
    const NS = 'tft-practice/v1';
    const SLUG = '(?P<slug>[a-z0-9]+(?:-[a-z0-9]+)*)';

    public static function register() {
        register_rest_route(self::NS, '/topics', [
            'methods' => 'GET', 'callback' => [__CLASS__, 'topics'], 'permission_callback' => '__return_true',
        ]);
        register_rest_route(self::NS, '/topics/' . self::SLUG, [
            'methods' => 'GET', 'callback' => [__CLASS__, 'topic'], 'permission_callback' => '__return_true',
        ]);
        register_rest_route(self::NS, '/topics/' . self::SLUG . '/check', [
            'methods' => 'POST', 'callback' => [__CLASS__, 'check'], 'permission_callback' => '__return_true',
            'args' => [
                'id' => ['required' => true, 'type' => 'string', 'validate_callback' => function ($v) {
                    return is_string($v) && preg_match('/^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$/D', $v) === 1;
                }],
                'choice' => ['required' => true, 'type' => 'string', 'enum' => ['A', 'B', 'C', 'D']],
                'grant' => ['required' => false, 'type' => 'string'],
            ],
        ]);
    }

    /** The topic if the current user may see it, else null. */
    public static function visible_topic($slug) {
        $t = TFTP_Store::get_topic($slug);
        if (!$t) { return null; }
        if ($t['status'] !== 'published' && !current_user_can('manage_options')) { return null; }
        return $t;
    }

    public static function public_topic(array $t) {
        return ['slug' => $t['slug'], 'title' => $t['title'], 'source' => $t['source'],
                'description' => $t['description'], 'status' => $t['status'],
                'access' => TFTP_Access::is_gated($t) ? TFTP_Access::SUBSCRIBERS : TFTP_Access::EVERYONE];
    }

    private static function subscribers_only_error() {
        return new WP_Error('tftp_subscribers_only', 'This topic is free for subscribers. Subscribe on the topic page to practise it.', ['status' => 403]);
    }

    private static function no_store(WP_REST_Response $response) {
        $response->header('Cache-Control', 'no-store, private');
        return $response;
    }

    /** A question as sent to the browser: everything except the answer. */
    public static function public_question(array $q) {
        return ['id' => $q['id'], 'section' => $q['section'], 'difficulty' => $q['difficulty'],
                'standard' => $q['standard'], 'prompt' => $q['prompt'], 'code' => $q['code'],
                'options' => $q['options']];
    }

    public static function topics() {
        $out = [];
        foreach (TFTP_Store::list_topics(true) as $t) {
            $out[] = self::public_topic($t) + ['url' => TFTP_Frontend::topic_url($t),
                'counts' => ['total' => $t['total'], 'Easy' => $t['easy'], 'Medium' => $t['medium'], 'Hard' => $t['hard']]];
        }
        return rest_ensure_response($out);
    }

    public static function topic(WP_REST_Request $req) {
        $t = self::visible_topic($req['slug']);
        if (!$t) { return new WP_Error('tftp_not_found', 'Topic not found.', ['status' => 404]); }
        $all = array_values(TFTP_Store::get_questions((int) $t['id']));
        $data = ['topic' => self::public_topic($t)];
        if (TFTP_Access::can_practise($t)) {
            $data['questions'] = array_map([__CLASS__, 'public_question'], $all);
        } else {
            $data['questions'] = array_map([__CLASS__, 'public_question'], TFTP_Access::preview_questions($all));
            $data['preview'] = ['total' => count($all)];
        }
        $response = rest_ensure_response($data);
        return TFTP_Access::is_gated($t) ? self::no_store($response) : $response;
    }

    public static function check(WP_REST_Request $req) {
        $t = self::visible_topic($req['slug']);
        if (!$t) { return new WP_Error('tftp_not_found', 'Topic not found.', ['status' => 404]); }
        $q = TFTP_Store::get_question((int) $t['id'], $req['id']);
        if (!$q) { return new WP_Error('tftp_not_found', 'Question not found.', ['status' => 404]); }
        if (!TFTP_Access::can_practise($t)
            && !TFTP_Access::grant_valid($t['slug'], $req['grant'])
            && !TFTP_Access::in_preview(TFTP_Store::get_questions((int) $t['id']), $q['id'])) {
            return self::subscribers_only_error();
        }
        $response = rest_ensure_response(['id' => $q['id'], 'correct' => $req['choice'] === $q['key'],
                                          'key' => $q['key'], 'solution' => $q['solution']]);
        return self::no_store($response);
    }
}
