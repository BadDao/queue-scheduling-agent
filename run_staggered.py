"""Exploratory mechanism family; designed after the six-job explanatory example.
Not a preregistered main benchmark and not calibrated to the main load 0.88.
"""
from pathlib import Path
import argparse,hashlib,json,random,time
from queue_lab import Request
from v4_agent import simulate_v4
from run_final import aggregate
import fast_v4

def jobs_for(seed):
    rng=random.Random(seed);jobs=[]
    for b in range(333):
        base=b*20.
        arrivals=[base]*4+[base+.4,base+.6]
        services=[rng.uniform(1.5,1.9) for _ in range(3)]+[rng.uniform(.9,1.1),rng.uniform(.85,1.15),rng.uniform(10,14)]
        for a,s in zip(arrivals,services):
            estimate=max(.1,s*rng.lognormvariate(-.5*.02**2,.02))
            jobs.append(Request(len(jobs),a,rng.randrange(3),estimate,s))
    return jobs
def main():
    p=argparse.ArgumentParser();p.add_argument('--output-dir',default='generated/staggered');args=p.parse_args()
    out=Path(args.output_dir);out.mkdir(parents=True,exist_ok=True)
    root=Path(__file__).resolve().parent
    protocol=dict(purpose='exploratory condition-of-applicability, designed after mechanism example; separate from main confirmatory study',seeds=list(range(900,920)),episodes=333,requests=1998,episode_gap=20,arrival_offsets=[0,0,0,0,.4,.6],busy_service_range=[1.5,1.9],initial_short_range=[.9,1.1],queued_short_range=[.85,1.15],queued_long_range=[10,14],estimate_log_sigma=.02,load_calibrated=False,margin=.005,parameter_selection='V4 margin frozen from earlier development; no tuning on this family',sources={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in [Path(__file__),root/'v4_agent.py',root/'fast_v4.py',root/'final_agent.py',root/'queue_lab.py']})
    (out/'protocol.json').write_text(json.dumps(protocol,indent=2));fast_v4.enable();rows=[];start=time.time()
    for seed in range(900,920):
        jobs=jobs_for(seed);fingerprint=hashlib.sha256(repr(jobs).encode()).hexdigest()
        for method in ('fifo','v3','v4'):
            r=simulate_v4(jobs,method,margin=.005)
            row={k:v for k,v in r.items() if k not in ('requests','events')}
            row.update(phase='exploratory',scenario='staggered',load='not_calibrated',seed=seed,workload_sha256=fingerprint,audit_passed=True);rows.append(row)
            if seed==900:(out/f'trace_{method}.json').write_text(json.dumps(r,separators=(',',':')))
        print('staggered',seed,'done',flush=True)
    (out/'runs.json').write_text(json.dumps(rows,indent=2));(out/'aggregate.json').write_text(json.dumps(aggregate(rows),indent=2))
    (out/'execution.json').write_text(json.dumps(dict(runs=len(rows),elapsed_seconds=time.time()-start,completed=True),indent=2))
if __name__=='__main__':main()
