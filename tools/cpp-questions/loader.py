"""Load question sources from a batch directory.

A batch directory contains one or more qs*.py files. Each calls
q(category, difficulty, standard, prompt, code, correct, wrong, solution, test)
once per question. See CLAUDE.md for the field and test formats.
"""
import glob, os

def load(batch_dir):
    Q = []
    def q(cat, diff, std, prompt, code, correct, wrong, sol, test=None):
        Q.append(dict(category=cat, difficulty=diff, standard=std, prompt=prompt, code=code,
                      correct=correct, wrong=wrong, solution=sol, test=test))
    for f in sorted(glob.glob(os.path.join(batch_dir, 'qs*.py'))):
        exec(open(f).read(), {'q': q})
    return Q
