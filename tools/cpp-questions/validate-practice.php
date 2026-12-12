<?php
// Runs the Learn by Practice plugin's own importer over a topic file and checks
// for IDs or content that clash with other practice topics. See validate-practice.sh.
define('ABSPATH', '/');
require '/plugin/includes/class-tftp-importer.php';
$name = getenv('NEW_NAME');
$p = TFTP_Importer::parse(file_get_contents('/new.json'));
$bad = count($p['errors']);
foreach ($p['errors'] as $e) { echo "ERROR: $e\n"; }
if (!$p['topic']) { echo "ERROR: the file has no topic block\n"; $bad++; }
$fp = function ($q) { return hash('sha256', preg_replace('/\s+/u', ' ', strtolower($q['prompt'])) . "\n" . $q['code']); };
$mine = [];
foreach ($p['questions'] as $q) {
    $h = $fp($q);
    if (isset($mine[$h])) { echo "DUPLICATE content inside the file: {$q['id']} and {$mine[$h]}\n"; $bad++; }
    $mine[$h] = $q['id'];
}
$others = 0;
foreach (glob('/banks/*.json') as $file) {
    if (substr($file, -11) === '.blind.json' || basename($file) === $name) { continue; }
    $o = TFTP_Importer::parse(file_get_contents($file));
    if ($o['topic'] && $p['topic'] && $o['topic']['slug'] === $p['topic']['slug']) { echo "ERROR: slug also used by " . basename($file) . "\n"; $bad++; }
    foreach ($o['questions'] as $q) {
        $others++;
        foreach ($p['questions'] as $n) { if ($n['id'] === $q['id']) { echo "DUPLICATE ID {$q['id']} (also in " . basename($file) . ")\n"; $bad++; } }
        if (isset($mine[$fp($q)])) { echo "DUPLICATE content: {$mine[$fp($q)]} matches {$q['id']} in " . basename($file) . "\n"; $bad++; }
    }
}
echo $bad ? "FAILED\n" : "OK: " . count($p['questions']) . " questions valid, no clash with $others questions in other topics\n";
exit($bad ? 1 : 0);
