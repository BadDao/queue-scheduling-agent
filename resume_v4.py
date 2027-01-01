"""Checkpoint resume with an exact binary-rational mean optimization.
Only arithmetic implementation changes. Already completed runs are reused verbatim.
"""
from pathlib import Path
import argparse,hashlib,json,types,statistics,random,time
import v4_agent,run_v4,fast_v4

def exact_mean(values):
    # All rollout responses are finite floats. Their denominators are powers of 2.
    parts={}
    for value in values:
        n,d=value.as_integer_ratio();parts[d]=parts.get(d,0)+n
    denominator=max(parts)
    numerator=sum(n*(denominator//d) for d,n in parts.items())
    return numerator/(denominator*len(values))

def enable_exact():
    namespace=dict(v4_agent.__dict__)
    namespace['statistics']=types.SimpleNamespace(mean=exact_mean)
    fast_v4.CachedPlanner.choose=types.FunctionType(fast_v4.OriginalPlanner.choose.__code__,namespace)
    fast_v4.enable()

def check_equivalence():
    rng=random.Random(61)
    for i in range(2000):
        xs=[rng.random()*10**rng.randrange(-5,6) for _ in range(1+i%40)]
        assert exact_mean(xs)==statistics.mean(xs)
    jobs=run_v4.make_jobs('burst',600,n=400)
    original_choose=fast_v4.CachedPlanner.choose
    fast_v4.enable();a=v4_agent.simulate_v4(jobs)
    enable_exact();b=v4_agent.simulate_v4(jobs)
    for key in ['requests','metrics','events','local_changes']:assert a[key]==b[key],key
    return dict(mean_lists_compared=2000,full_requests_compared=400,events_exactly_equal=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output-dir',default='generated/v4_study');p.add_argument('--check-only',action='store_true');a=p.parse_args()
    checked=check_equivalence()
    if a.check_only:print(checked);raise SystemExit(0)
    out=Path(a.output_dir);out.mkdir(parents=True,exist_ok=True)
    old=json.loads((out/'test_runs.json').read_text()) if (out/'test_runs.json').exists() else []
    reused={(r['workload_sha256'],r['method']):r for r in old}
    core=run_v4.simulate_v4
    def cached_sim(jobs,method,**kw):
        fingerprint=hashlib.sha256(repr(jobs).encode()).hexdigest();key=(fingerprint,method)
        if key in reused:
            r=reused[key]
            if r['phase']=='test' and r['seed']==700:
                return json.loads((out/'traces'/f'{r["scenario"]}_{method}.json').read_text())
            return r
        return core(jobs,method,**kw)
    run_v4.simulate_v4=cached_sim
    source=Path(__file__)
    (out/'exact_mean_protocol.json').write_text(json.dumps(dict(checks=checked,reused_runs=len(old),source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),implementation='exact rational aggregation of binary floats; identical to statistics.mean'),indent=2))
    run_v4.run('test',out)
