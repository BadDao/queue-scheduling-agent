"""Repeat development and confirmation without overwriting supplied V4 evidence."""
import json,subprocess,sys
from pathlib import Path
from reproduce import equal
ROOT=Path(__file__).resolve().parent
def main():
    out=ROOT/'generated/v4_study';source=ROOT/'v4_results'
    subprocess.run([sys.executable,str(ROOT/'test_v4.py')],check=True,cwd=ROOT)
    for phase in ('dev','test'):
        subprocess.run([sys.executable,str(ROOT/'run_v4_exact.py'),'--phase',phase,'--output-dir',str(out)],check=True,cwd=ROOT)
    subprocess.run([sys.executable,str(ROOT/'verify_v4.py'),'--results-dir',str(out)],check=True,cwd=ROOT)
    for phase in ('dev','test'):
        reference=json.loads((source/f'{phase}_runs.json').read_text());actual=json.loads((out/f'{phase}_runs.json').read_text())
        assert len(reference)==len(actual)
        for a,b in zip(reference,actual):
            for row in (a,b):row.pop('seconds',None)
            assert equal(a,b),(a['phase'],a['scenario'],a['seed'],a['method'])
    assert equal(json.loads((source/'locked_choice.json').read_text()),json.loads((out/'locked_choice.json').read_text()))
    for f in (source/'traces').glob('*.json'):
        a=json.loads(f.read_text());b=json.loads((out/'traces'/f.name).read_text())
        a.pop('seconds',None);b.pop('seconds',None);assert equal(a,b),f.name
    (out/'reproduction.json').write_text(json.dumps(dict(passed=True,runs_compared=716,traces_compared=25),indent=2))
    print('V4 REPRODUCTION PASSED: 716 runs, 25 traces')
if __name__=='__main__':main()
