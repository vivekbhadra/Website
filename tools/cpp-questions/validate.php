<?php
// Runs the plugin's own validator over a question file and checks for
// duplicate IDs/fingerprints against every other bank. See validate.sh.
define('ABSPATH', '/');
foreach (['register_activation_hook', 'add_action', 'add_shortcode'] as $f) { eval("function $f(...\$a){}"); }
require '/plugin/techfortalk-daily-cpp-stepped.php';
$ids = []; $fp = []; $dups = 0;
$files = glob('/banks/*.json');
$files[] = '/plugin/data/questions.json';
$files[] = '/new.json';
foreach (array_unique($files) as $file) {
    if (substr($file, -11) === '.blind.json' || basename($file) === getenv('NEW_NAME')) { continue; }
    foreach (json_decode(file_get_contents($file), true) as $q) {
        $v = TFT_Daily_CPP_Stepped::validate($q);
        $h = hash('sha256', preg_replace('/\s+/u', ' ', strtolower($v['prompt'])) . "\n" . $v['code']);
        if ($file === '/new.json' && (isset($ids[$v['id']]) || isset($fp[$h]))) { echo "DUPLICATE {$v['id']}\n"; $dups++; }
        $ids[$v['id']] = 1; $fp[$h] = 1;
    }
}
echo $dups ? "FAILED\n" : "OK: new file valid, no duplicates (" . count($ids) . " questions in all banks)\n";
exit($dups ? 1 : 0);
