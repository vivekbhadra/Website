"""Build the upload JSON from a batch and run the format checks.

Usage: python3 -I build.py <batch_dir> <first_id_number> <out.json>
       python3 -I build.py --practice <batch_dir> <out.json>   (Learn by Practice topic file;
         a batch whose topic.json has "extends" appends to an earlier batch, keeping its IDs)
Example: python3 -I build.py batches/0181-0240 181 ../../plugins/questions/cpp-questions-tft-0181-0240.json

Checks: exactly 4 distinct options, plain ASCII only, PHP field limits, no ID
clash with existing banks, key letters balanced, each day of 5 mixed in topic
and difficulty, and a warning when the correct option is often the longest.
Practice topics also must not mention a chapter, the book, a figure or an
example number, and their source must be empty.
Also writes <out>.blind.json (no keys or solutions) for blind review.
"""
import json, random, collections, glob, os, re, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from loader import load

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
LIMITS = dict(id=80, category=80, difficulty=30, standard=40, prompt=4000, code=12000, solution=6000)
# Practice topics must not refer to the book they come from (see CLAUDE.md).
BOOK_REF = re.compile(r'\bchapters?\b|\b(?:this|the|my|our) book\b|\bfigures?\s+\d|\bexamples?\s+\d+\.\d+', re.I)

def existing():
    qs = []
    for f in glob.glob(os.path.join(REPO, 'plugins', 'questions', '*.json')):
        if not f.endswith('.blind.json'): qs += json.load(open(f))
    for z in glob.glob(os.path.join(REPO, 'plugins', 'techfortalk-daily-cpp-stepped*.zip')):
        with zipfile.ZipFile(z) as zf:
            for n in zf.namelist():
                if n.endswith('data/questions.json'): qs += json.loads(zf.read(n))
    return qs

def check_text(r, errors, limits):
    for f, m in limits.items():
        if f in r and len(r[f].encode()) > m: errors.append(f"{r['id']}: {f} too long")
    for f, v in r.items():
        for s in (v if isinstance(v, list) else [v]):
            bad = sorted({c for c in s if not (32 <= ord(c) < 127 or c == '\n')})
            if bad: errors.append(f"{r['id']}: non-ASCII/control chars in {f}: {bad!r}")
    if len(r['options']) != 4 or len(set(r['options'])) != 4: errors.append(f"{r['id']}: need 4 distinct options")

def report(out, field):
    n = len(out)
    longest = sum(1 for r in out if max(range(4), key=lambda i: len(r['options'][i])) == 'ABCD'.index(r['key']))
    print('keys:', dict(collections.Counter(r['key'] for r in out)))
    print('difficulty:', dict(collections.Counter(r['difficulty'] for r in out)))
    print(field + ':', dict(collections.Counter(r[field] for r in out)))
    print(f'correct option is the longest in {longest} of {n} (chance is about {n // 4})')
    if longest > n * 0.35: print('WARNING: answer guessable by length; rebalance option lengths')

def practice_records(batch):
    """Records for a practice batch. A batch whose topic.json has "extends" adds
    questions to an earlier batch: the earlier questions keep their IDs, keys and
    option order exactly, and the new ones are numbered after them."""
    meta = json.load(open(os.path.join(batch, 'topic.json')))
    base, new_only = [], []
    if 'extends' in meta:
        base_meta, base, _ = practice_records(os.path.normpath(os.path.join(batch, meta['extends'])))
        meta = dict(base_meta, **{k: v for k, v in meta.items() if k != 'extends'})
    Q = load(batch); n = len(Q)
    assert n % 4 == 0, f'{batch}: {n} questions: use a multiple of 4 so answer letters balance'
    start = len(base)
    order = sorted(Q, key=lambda x: meta['sections'].index(x['category']))   # stable: keeps authoring order within a section
    rng = random.Random(meta['slug'] if not start else f"{meta['slug']}#{start}")
    keys = list('ABCD') * (n // 4); rng.shuffle(keys)
    errors = []
    if meta.get('source', '') != '': errors.append('topic.json: "source" must be empty')
    for f in ('title', 'description'):
        if BOOK_REF.search(meta.get(f, '')): errors.append(f'topic.json: {f} refers to the book: {BOOK_REF.search(meta[f]).group(0)!r}')
    for i, (x, k) in enumerate(zip(order, keys)):
        if x['difficulty'] not in ('Easy', 'Medium', 'Hard'): errors.append(f"{x['prompt'][:40]}: bad difficulty")
        opts = [o.strip() for o in x['wrong']]; opts.insert('ABCD'.index(k), x['correct'].strip())
        r = {'id': f"{meta['id_prefix']}-{start + i + 1:03d}", 'section': x['category'], 'difficulty': x['difficulty'],
             'standard': x['standard'], 'prompt': x['prompt'].strip(), 'code': x['code'].strip(),
             'options': opts, 'key': k, 'solution': x['solution'].strip()}
        check_text(r, errors, dict(id=40, section=80, standard=40, prompt=4000, code=12000, solution=6000))
        for f in ('prompt', 'code', 'options', 'solution'):
            for v in (r[f] if isinstance(r[f], list) else [r[f]]):
                m = BOOK_REF.search(v)
                if m: errors.append(f"{r['id']}: {f} refers to the book: {m.group(0)!r}")
        new_only.append(r)
    if errors: sys.exit('\n'.join(errors))
    # Display order: by section; within a section, earlier batches first.
    merged = sorted(base + new_only, key=lambda r: meta['sections'].index(r['section']))
    return meta, merged, new_only

def practice(batch, out_path):
    """Practice topic file: chapter order, Easy/Medium/Hard, own ID prefix."""
    meta, merged, new_only = practice_records(batch)
    if len(new_only) != len(merged):
        print(f'-- new questions in this batch ({new_only[0]["id"]} to {new_only[-1]["id"]}):')
    report(new_only, 'section')
    if len(new_only) != len(merged):
        print(f'-- whole topic: {len(merged)} questions')
        report(merged, 'section')
    topic = {k: meta[k] for k in ('slug', 'title', 'source', 'description')}
    json.dump({'format': 'tft-practice-topic/1', 'topic': topic, 'questions': merged}, open(out_path, 'w'), indent=2)
    json.dump([{k: r[k] for k in ('id', 'standard', 'prompt', 'code', 'options')} for r in new_only],
              open(out_path[:-5] + '.blind.json', 'w'), indent=2)
    print('wrote', out_path, '(blind file has only the new questions)')

def main():
    if sys.argv[1] == '--practice':
        return practice(sys.argv[2], sys.argv[3])
    batch, first, out_path = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    Q = load(batch); n = len(Q)
    assert n % 20 == 0, f'{n} questions: use a multiple of 20 so keys balance and days are full'
    rng = random.Random(first)
    for _ in range(20000):
        order = Q[:]; rng.shuffle(order)
        if all(order[i]['category'] != order[i + 1]['category'] for i in range(n - 1)) and \
           all(len({x['category'] for x in order[d:d + 5]}) >= 4 and len({x['difficulty'] for x in order[d:d + 5]}) >= 2
               for d in range(0, n, 5)):
            break
    else:
        sys.exit('Could not find a mixed daily ordering; broaden categories or difficulties')
    keys = list('ABCD') * (n // 4); rng.shuffle(keys)
    out = []
    for i, (x, k) in enumerate(zip(order, keys)):
        opts = [o.strip() for o in x['wrong']]; opts.insert('ABCD'.index(k), x['correct'].strip())
        out.append({'id': f'tft-{first + i:04d}', 'category': x['category'], 'difficulty': x['difficulty'],
                    'standard': x['standard'], 'prompt': x['prompt'].strip(), 'code': x['code'].strip(),
                    'options': opts, 'key': k, 'solution': x['solution'].strip()})
    old_ids = {q['id'] for q in existing()}
    errors = []
    for r in out:
        if r['id'] in old_ids: errors.append(f"{r['id']}: ID already exists")
        if len(r['options']) != 4 or len(set(r['options'])) != 4: errors.append(f"{r['id']}: need 4 distinct options")
        if r['difficulty'] not in ('Beginner', 'Intermediate', 'Advanced'): errors.append(f"{r['id']}: bad difficulty")
        for f, m in LIMITS.items():
            if len(r[f].encode()) > m: errors.append(f"{r['id']}: {f} too long")
        for f, v in r.items():
            for s in (v if isinstance(v, list) else [v]):
                bad = sorted({c for c in s if not (32 <= ord(c) < 127 or c == '\n')})
                if bad: errors.append(f"{r['id']}: non-ASCII/control chars in {f}: {bad!r}")
    if errors: sys.exit('\n'.join(errors))
    longest = sum(1 for r in out if max(range(4), key=lambda i: len(r['options'][i])) == 'ABCD'.index(r['key']))
    print('keys:', dict(collections.Counter(r['key'] for r in out)))
    print('difficulty:', dict(collections.Counter(r['difficulty'] for r in out)))
    print('categories:', dict(collections.Counter(r['category'] for r in out)))
    print(f'correct option is the longest in {longest} of {n} (chance is about {n // 4})')
    if longest > n * 0.35: print('WARNING: answer guessable by length; rebalance option lengths')
    json.dump(out, open(out_path, 'w'), indent=2)
    json.dump([{k: r[k] for k in ('id', 'standard', 'prompt', 'code', 'options')} for r in out],
              open(out_path[:-5] + '.blind.json', 'w'), indent=2)
    print('wrote', out_path)

main()
