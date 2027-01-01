"""Repeat the separate exploratory family; compare all scientific records."""
from pathlib import Path
import json,sys
import resume_v4,run_staggered
from reproduce import equal
ROOT=Path(__file__).resolve().parent
if __name__=='__main__':
    resume_v4.check_equivalence();out=ROOT/'generated/staggered'
    sys.argv=['run_staggered.py','--output-dir',str(out)];run_staggered.main()
    source=ROOT/'v4_results/staggered'
    a=json.loads((source/'runs.json').read_text());b=json.loads((out/'runs.json').read_text())
    assert len(a)==len(b)==60
    for x,y in zip(a,b):
        x.pop('seconds',None);y.pop('seconds',None);assert equal(x,y)
    for method in ['fifo','v3','v4']:
        x=json.loads((source/f'trace_{method}.json').read_text());y=json.loads((out/f'trace_{method}.json').read_text())
        x.pop('seconds',None);y.pop('seconds',None);assert equal(x,y)
    (out/'reproduction.json').write_text(json.dumps(dict(passed=True,runs_compared=60,traces_compared=3),indent=2))
    print('EXPLORATORY REPRODUCTION PASSED: 60 runs, 3 traces')
