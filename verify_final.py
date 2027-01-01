"""Verify causal interfaces, mathematical special case and saved evidence."""
import hashlib,itertools,json,math,unittest
from pathlib import Path
from queue_lab import Request,Visible,workload,cvar,audit,metrics
from final_agent import Planner,simulate_final

ROOT=Path(__file__).resolve().parent
class Checks(unittest.TestCase):
    def test_visibility(self):
        j=Visible(0,0,0,2)
        self.assertFalse(hasattr(j,'service'))
        self.assertFalse(hasattr(j,'finish'))
        a=Planner('v3',4);a.arrive(j);a.choose([j],0,[])
        self.assertEqual(a.ratio,[1.,1.,1.])
    def test_calibration_completion(self):
        a=Planner('v3',4);j=Visible(0,0,1,2);a.complete(j,4,5)
        self.assertAlmostEqual(a.predict(j),2.2)
    def test_disable_calibration(self):
        a=Planner('v3_no_calibration',4);j=Visible(0,0,1,2);a.complete(j,4,5)
        self.assertEqual(a.predict(j),2)
    def test_guard_ablation(self):
        jobs=[Visible(0,0,0,1),Visible(1,30,1,1)]
        a=Planner('v3',1);b=Planner('v3_no_guard',1)
        for j in jobs:a.arrive(j);b.arrive(j)
        self.assertEqual(a.choose(jobs,40,[])[1],'guard')
        self.assertNotEqual(b.choose(jobs,40,[])[1],'guard')
    def test_schedule_invariants(self):
        for s in ('stationary','burst','drift','noisy'):
            self.assertTrue(audit(simulate_final(workload(s,6,n=150),'v3')))
    def test_cvar_fraction(self):
        self.assertAlmostEqual(cvar([1,2,3,10],.625),(10+.5*3)/1.5)

def exact_special_case():
    sizes=[1,4,12,2,8,3,7];ordered=sorted(sizes)
    def completion(seq):
        result=[];t=0
        for s in seq:t+=s;result.append(t)
        return result
    optimal=completion(ordered);count=0
    for seq in itertools.permutations(sizes):
        row=completion(seq)
        assert all(x>=y for x,y in zip(row,optimal))
        for alpha in (.5,.75,.95):assert cvar(row,alpha)>=cvar(optimal,alpha)-1e-10
        count+=1
    return dict(instance=sizes,assumptions='single server, all arrivals zero, known positive service times, no idle, no preemption',permutations=count,alphas=[.5,.75,.95],spt_completion=optimal,spt_cvar={str(a):cvar(optimal,a) for a in (.5,.75,.95)},passed=True)
def verify_saved(path=None):
    path=ROOT/'results' if path is None else Path(path)
    protocol=json.loads((path/'protocol.json').read_text());rows=json.loads((path/'runs.json').read_text())
    assert len(rows)==880
    groups={}
    for r in rows:
        key=(r['phase'],r['scenario'],r['load'],r['seed'])
        groups.setdefault(key,[]).append(r)
        assert r['audit_passed']
    for g in groups.values():
        assert len({r['workload_sha256'] for r in g})==1
        assert len({r['method'] for r in g})==len(g)
    seeds=[set(protocol[k]) for k in ('development_seeds','test_seeds','ood_seeds')]
    assert all(not(a&b) for a,b in itertools.combinations(seeds,2))
    for name,h in protocol['sources'].items():assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==h
    for p in (path/'traces').glob('*.json'):
        r=json.loads(p.read_text());assert audit(r)
        m=metrics(r['requests'],max(j['arrival'] for j in r['requests']),sum(j['service'] for j in r['requests']),r['servers'])
        assert m==r['metrics']
    return dict(passed=True,runs=len(rows),paired_workloads=len(groups),trace_files=len(list((path/'traces').glob('*.json'))))
if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--results-dir',default=str(ROOT/'results'));args=parser.parse_args();evidence=Path(args.results_dir)
    tests=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Checks))
    if not tests.wasSuccessful():raise SystemExit(1)
    proof=exact_special_case();evidence.mkdir(parents=True,exist_ok=True)
    (evidence/'exact_special_case.json').write_text(json.dumps(proof,indent=2))
    print(proof)
    if (evidence/'execution.json').exists():
        verified=verify_saved(evidence);(evidence/'verification.json').write_text(json.dumps(verified,indent=2));print(verified)
