=== Learn by Practice (Tech For Talk) ===
Requires at least: 6.0
Requires PHP: 7.4
Stable tag: 1.2.2
License: GPL-2.0-or-later

Topic-based C++ practice questions with instant feedback, one page per topic.

== Description ==

* Questions are stored in two database tables (prefix_tftp_topics and prefix_tftp_questions), so they are part of every normal database backup.
* Admin page: Learn by Practice in the dashboard menu.
* Upload a topic file, or a file with only questions to add to an existing topic. Every upload is validated and previewed; nothing is saved until you confirm.
* Upload modes: Add new only, Add and update (overwrite questions with the same ID, for corrections) and Replace all.
* Topics start as drafts that only administrators can see. Publish them on the topic's Edit screen.
* Export any topic as JSON in the same format that it is uploaded in.
* Answer keys and solutions are not sent to the page; each answer is checked by the REST API (tft-practice/v1).
* Visitors' progress is saved in their browser.

== Shortcodes ==

[techfortalk_practice topic="topic-slug"]  The practice set for one topic.
[techfortalk_practice_topics]              An index of all published topics.

Suggested pages: a parent page with the slug learn-by-practice containing the index shortcode, and one child page per topic whose slug is the topic slug.

== File format ==

Topic file:

{"format": "tft-practice-topic/1",
 "topic": {"slug": "...", "title": "...", "source": "", "description": "..."},
 "questions": [{"id": "asv-001", "section": "...", "difficulty": "Easy|Medium|Hard", "standard": "C++11+",
                "prompt": "...", "code": "...", "options": ["...", "...", "...", "..."], "key": "A", "solution": "..."}]}

Questions-only file: {"questions": [...]} or a bare JSON array of questions. Choose the topic on the upload form.

== Uninstalling ==

Deactivating or deleting the plugin keeps all topics and questions, unless "Delete all topics and questions when the plugin is deleted" is ticked on the admin page.
