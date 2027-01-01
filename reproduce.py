"""Repeat 880 runs, verify and compare deterministic scientific fields."""
import json,subprocess,sys,math
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def equal(a,b):
    if isinstance(a,dict):return a.keys()==b.keys() and all(equal(a[k],b[k]) for k in a)
    if isinstance(a,list):return len(a)==len(b) and all(equal(x,y) for x,y in zip(a,b))
    if isinstance(a,(int,float)) and isinstance(b,(int,float)):return math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-10)
    return a==b
def main():
    generated=ROOT/'generated/final_study'
    subprocess.run([sys.executable,str(ROOT/'run_final.py'),'--output-dir',str(generated)],check=True,cwd=ROOT)
    subprocess.run([sys.executable,str(ROOT/'verify_final.py'),'--results-dir',str(generated)],check=True,cwd=ROOT)
    expected=json.loads((ROOT/'results/runs.json').read_text());actual=json.loads((generated/'runs.json').read_text())
    assert len(expected)==len(actual)==880
    for a,b in zip(expected,actual):
        for r in (a,b):r.pop('seconds',None)
        assert equal(a,b),(a['phase'],a['scenario'],a['seed'],a['method'])
    for ref in (ROOT/'results/traces').glob('*.json'):
        a=json.loads(ref.read_text());b=json.loads((generated/'traces'/ref.name).read_text())
        a.pop('seconds',None);b.pop('seconds',None);assert equal(a,b),ref.name
    (generated/'reproduction.json').write_text(json.dumps({'passed':True,'runs_compared':880,'traces_compared':45},indent=2))
    print('REPRODUCTION PASSED: 880 runs, 45 complete traces')
if __name__=='__main__':main()
