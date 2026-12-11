<?php
if (!defined('ABSPATH')) { exit; }

/**
 * Validates an uploaded file and turns it into an import plan, which is shown
 * to the admin for confirmation before anything is written.
 *
 * Accepted files:
 *  - a topic file:      {"format": "tft-practice-topic/1", "topic": {...}, "questions": [...]}
 *  - a questions file:  {"questions": [...]}  or a bare JSON array of questions,
 *                       imported into a topic chosen on the upload form.
 *
 * Modes:
 *  - add:     insert questions whose ID is new to the topic; leave existing ones untouched
 *  - update:  as add, and overwrite existing questions that have the same ID
 *  - replace: make the topic match the file exactly (questions not in the file are removed)
 */
final class TFTP_Importer {
    const MAX_BYTES = 2097152; // 2 MiB
    const MODES = ['add', 'update', 'replace'];
    const DIFFICULTY_ALIASES = ['beginner' => 'Easy', 'easy' => 'Easy', 'intermediate' => 'Medium',
                                'medium' => 'Medium', 'advanced' => 'Hard', 'hard' => 'Hard'];

    /** Decode and validate. Returns ['topic' => array|null, 'questions' => list, 'errors' => list]. */
    public static function parse($json) {
        $errors = [];
        if (strlen($json) > self::MAX_BYTES) { return self::fail('The file is larger than 2 MB.'); }
        if (preg_match('//u', $json) !== 1) { return self::fail('The file is not valid UTF-8 text.'); }
        $json = preg_replace('/^\xEF\xBB\xBF/', '', $json);
        $data = json_decode($json, true, 64);
        if (!is_array($data)) { return self::fail('The file is not valid JSON: ' . json_last_error_msg() . '.'); }

        $topic = null;
        if (array_keys($data) === range(0, count($data) - 1)) {
            $raw_questions = $data;                     // bare array
        } else {
            if (isset($data['format']) && $data['format'] !== 'tft-practice-topic/1') {
                return self::fail('Unsupported format "' . (is_string($data['format']) ? $data['format'] : '?') . '".');
            }
            if (isset($data['topic'])) {
                $topic = self::validate_topic($data['topic'], $errors);
            }
            if (!isset($data['questions']) || !is_array($data['questions'])) {
                $errors[] = 'The file has no "questions" list.';
                return ['topic' => $topic, 'questions' => [], 'errors' => $errors];
            }
            $raw_questions = $data['questions'];
        }
        if (!$raw_questions) { $errors[] = 'The file contains no questions.'; }

        $questions = [];
        $seen = [];
        foreach (array_values($raw_questions) as $i => $raw) {
            $label = 'Question ' . ($i + 1);
            if (is_array($raw) && isset($raw['id']) && is_string($raw['id'])) { $label .= ' (' . $raw['id'] . ')'; }
            $q = self::validate_question($raw, $label, $errors);
            if ($q === null) { continue; }
            if (isset($seen[$q['id']])) { $errors[] = "$label: the ID {$q['id']} appears more than once in the file."; continue; }
            $seen[$q['id']] = true;
            $questions[] = $q;
        }
        return ['topic' => $topic, 'questions' => $questions, 'errors' => $errors];
    }

    private static function fail($message) { return ['topic' => null, 'questions' => [], 'errors' => [$message]]; }

    private static function text($value, $max, $required = true) {
        if (!is_string($value)) { return null; }
        $value = trim(str_replace(["\r\n", "\r"], "\n", $value));
        if ($required && $value === '') { return null; }
        if (strlen($value) > $max || preg_match('//u', $value) !== 1) { return null; }
        return $value;
    }

    public static function validate_topic($raw, array &$errors) {
        if (!is_array($raw)) { $errors[] = 'Topic: "topic" must be an object.'; return null; }
        $slug = isset($raw['slug']) && is_string($raw['slug']) ? strtolower(trim($raw['slug'])) : '';
        if (!preg_match('/^[a-z0-9]+(?:-[a-z0-9]+)*$/D', $slug) || strlen($slug) > 100) {
            $errors[] = 'Topic: "slug" must use lower-case letters, digits and single hyphens (at most 100 characters).';
        }
        $title = self::text($raw['title'] ?? null, 200);
        if ($title === null) { $errors[] = 'Topic: "title" is required (at most 200 characters).'; }
        $source = self::text($raw['source'] ?? '', 200, false);
        if ($source === null) { $errors[] = 'Topic: "source" must be text of at most 200 characters.'; }
        $description = self::text($raw['description'] ?? '', 2000, false);
        if ($description === null) { $errors[] = 'Topic: "description" must be text of at most 2000 characters.'; }
        return ['slug' => $slug, 'title' => (string) $title, 'source' => (string) $source, 'description' => (string) $description];
    }

    public static function validate_question($raw, $label, array &$errors) {
        if (!is_array($raw)) { $errors[] = "$label: must be an object."; return null; }
        $before = count($errors);
        $id = isset($raw['id']) && is_string($raw['id']) ? trim($raw['id']) : '';
        if (!preg_match('/^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$/D', $id)) {
            $errors[] = "$label: \"id\" is required, using letters, digits, hyphens or underscores (at most 80 characters).";
        }
        $section = self::text($raw['section'] ?? ($raw['category'] ?? ''), 80, false);
        if ($section === null) { $errors[] = "$label: \"section\" must be text of at most 80 characters."; }
        $difficulty = is_string($raw['difficulty'] ?? null) ? (self::DIFFICULTY_ALIASES[strtolower(trim($raw['difficulty']))] ?? null) : null;
        if ($difficulty === null) { $errors[] = "$label: \"difficulty\" must be Easy, Medium or Hard."; }
        $standard = self::text($raw['standard'] ?? '', 40, false);
        if ($standard === null) { $errors[] = "$label: \"standard\" must be text of at most 40 characters."; }
        $prompt = self::text($raw['prompt'] ?? null, 4000);
        if ($prompt === null) { $errors[] = "$label: \"prompt\" is required (at most 4000 characters)."; }
        $code = $raw['code'] ?? '';
        if (!is_string($code) || strlen($code) > 12000 || preg_match('//u', $code) !== 1) {
            $errors[] = "$label: \"code\" must be text of at most 12000 characters."; $code = '';
        }
        $code = rtrim(str_replace(["\r\n", "\r"], "\n", $code));
        $options = $raw['options'] ?? null;
        $clean = [];
        if (!is_array($options) || array_keys($options) !== [0, 1, 2, 3]) {
            $errors[] = "$label: \"options\" must be a list of exactly four answers.";
        } else {
            foreach ($options as $j => $opt) {
                $o = self::text($opt, 2000);
                if ($o === null) { $errors[] = "$label: option " . chr(65 + $j) . ' must be non-empty text of at most 2000 characters.'; }
                $clean[] = (string) $o;
            }
            if (count(array_unique($clean)) !== 4) { $errors[] = "$label: the four options must all be different."; }
        }
        $key = $raw['key'] ?? null;
        if (!in_array($key, ['A', 'B', 'C', 'D'], true)) { $errors[] = "$label: \"key\" must be A, B, C or D."; }
        $solution = self::text($raw['solution'] ?? null, 6000);
        if ($solution === null) { $errors[] = "$label: \"solution\" is required (at most 6000 characters)."; }
        if (count($errors) > $before) { return null; }
        return ['id' => $id, 'section' => $section, 'difficulty' => $difficulty, 'standard' => $standard,
                'prompt' => $prompt, 'code' => $code, 'options' => $clean, 'key' => $key, 'solution' => $solution];
    }

    /**
     * Work out what an import would change. $target_slug selects an existing
     * topic for files without topic details; otherwise the file's topic is used.
     */
    public static function plan(array $parsed, $mode, $target_slug) {
        $plan = ['errors' => $parsed['errors'], 'mode' => $mode, 'topic' => null, 'topic_exists' => false,
                 'topic_changes' => [], 'add' => [], 'update' => [], 'unchanged' => [], 'remove' => [], 'questions' => []];
        if (!in_array($mode, self::MODES, true)) { $plan['errors'][] = 'Unknown import mode.'; return $plan; }
        if ($plan['errors']) { return $plan; }

        if ($target_slug !== '') {
            $existing = TFTP_Store::get_topic($target_slug);
            if (!$existing) { $plan['errors'][] = 'The selected topic no longer exists.'; return $plan; }
            if ($parsed['topic'] && $parsed['topic']['slug'] !== $target_slug) {
                $plan['errors'][] = 'The file belongs to topic "' . $parsed['topic']['slug'] . '", but topic "' . $target_slug . '" was selected. Choose "Use the topic in the file" or the matching topic.';
                return $plan;
            }
            $topic = $parsed['topic'] ?: ['slug' => $existing['slug'], 'title' => $existing['title'],
                                          'source' => $existing['source'], 'description' => $existing['description']];
        } else {
            if (!$parsed['topic']) {
                $plan['errors'][] = 'This file has no topic details, so choose the topic to add the questions to.';
                return $plan;
            }
            $topic = $parsed['topic'];
            $existing = TFTP_Store::get_topic($topic['slug']);
        }
        $plan['topic'] = $topic;
        $plan['topic_exists'] = (bool) $existing;

        $current = $existing ? TFTP_Store::get_questions((int) $existing['id']) : [];
        if ($existing && $mode !== 'add') {
            foreach (['title', 'source', 'description'] as $f) {
                if ($topic[$f] !== $existing[$f]) { $plan['topic_changes'][] = $f; }
            }
        }
        $in_file = [];
        foreach ($parsed['questions'] as $q) {
            $in_file[$q['id']] = true;
            if (!isset($current[$q['id']])) {
                $plan['add'][] = $q['id'];
            } elseif ($mode === 'add') {
                $plan['unchanged'][] = $q['id'];
            } elseif ($current[$q['id']] == $q) {
                $plan['unchanged'][] = $q['id'];
            } else {
                $plan['update'][] = $q['id'];
            }
        }
        if ($mode === 'replace') {
            foreach (array_keys($current) as $uid) {
                if (!isset($in_file[$uid])) { $plan['remove'][] = (string) $uid; }
            }
        }
        $plan['questions'] = $parsed['questions'];
        return $plan;
    }

    /** Apply a confirmed plan in one transaction. Returns the topic ID. */
    public static function apply(array $plan) {
        return TFTP_Store::transaction(function () use ($plan) {
            $topic = $plan['topic'];
            $existing = TFTP_Store::get_topic($topic['slug']);
            if ($existing) {
                $topic_id = (int) $existing['id'];
                if ($plan['topic_changes']) {
                    TFTP_Store::update_topic($topic_id, ['title' => $topic['title'], 'source' => $topic['source'],
                                                         'description' => $topic['description']]);
                }
            } else {
                $topic_id = TFTP_Store::insert_topic($topic);
            }
            $current = TFTP_Store::get_questions($topic_id);
            $position = TFTP_Store::max_position($topic_id);
            foreach ($plan['questions'] as $i => $q) {
                if (!isset($current[$q['id']])) {
                    $pos = $plan['mode'] === 'replace' ? $i + 1 : ++$position;
                    TFTP_Store::insert_question($topic_id, $q, $pos);
                } elseif ($plan['mode'] === 'update') {
                    TFTP_Store::update_question($topic_id, $q);
                } elseif ($plan['mode'] === 'replace') {
                    TFTP_Store::update_question($topic_id, $q, $i + 1);
                }
            }
            if ($plan['mode'] === 'replace') {
                foreach ($plan['remove'] as $uid) { TFTP_Store::delete_question($topic_id, $uid); }
            }
            return $topic_id;
        });
    }

    /** Topic file for download, in the same format that can be uploaded again. */
    public static function export($topic_id) {
        $t = TFTP_Store::get_topic_by_id($topic_id);
        if (!$t) { return null; }
        return [
            'format' => 'tft-practice-topic/1',
            'topic' => ['slug' => $t['slug'], 'title' => $t['title'], 'source' => $t['source'], 'description' => $t['description']],
            'questions' => array_values(TFTP_Store::get_questions((int) $t['id'])),
        ];
    }
}
