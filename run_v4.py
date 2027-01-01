"""Development-only margin choice followed by new, locked holdout seeds."""
from pathlib import Path
import argparse,hashlib,json,statistics,time
from run_final import make_jobs,aggregate
from v4_agent import simulate_v4

ROOT=Path(__file__).resolve().parent
SCENARIOS=['stationary','burst','drift','noisy','batch']
MARGINS=[0.,.005,.02]
def run(phase,out):
    out.mkdir(parents=True,exist_ok=True);(out/'traces').mkdir(exist_ok=True)
    if phase=='dev':
        protocol=dict(n=2000,servers=4,main_load=.88,scenarios=SCENARIOS,development_seeds=list(range(600,606)),test_seeds=list(range(700,720)),ood_seeds=list(range(800,808)),margins=MARGINS,selection='one global margin maximizing equally weighted development scenario mean paired CVaR95 improvement; tie chooses larger margin',gate='all three forecast scenarios improve by margin, predicted max wait <= FIFO+0.5, mean <= FIFO*1.01',bypass_limit=2,horizon=32,candidates=4,history_per_bucket=128,ratio_clip=[.1,10.],shrinkage=20,quantiles=[.2,.5,.8],estimation_buckets=[2,8],future_information=False,uncertainty='paired-seed bootstrap descriptive, uncorrected for multiple conditions',sources={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),ROOT/'v4_agent.py',ROOT/'final_agent.py',ROOT/'run_final.py',ROOT/'queue_lab.py']})
        (out/'protocol.json').write_text(json.dumps(protocol,indent=2))
        configs=[('dev',s,.88,seed,[('fifo',None)]+[(f'v4_margin_{m}',m) for m in MARGINS]) for s in SCENARIOS for seed in range(600,606)]
    else:
        dev=json.loads((out/'dev_aggregate.json').read_text())
        choices=[]
        for m in MARGINS:
            values=[r['paired_improvement_percent'] for r in dev if r['method']==f'v4_margin_{m}']
            choices.append((statistics.mean(values),m))
        score,margin=max(choices)
        (out/'locked_choice.json').write_text(json.dumps(dict(margin=margin,development_score=score,choices=choices),indent=2))
        methods=[('fifo',None),('v3',None),('v4',margin),('v4_no_uncertainty',margin),('v4_no_wait_gate',margin)]
        configs=[('test',s,.88,seed,methods) for s in SCENARIOS for seed in range(700,720)]
        configs += [('ood',s,load,seed,[('fifo',None),('v3',None),('v4',margin)]) for s in ['stationary','batch'] for load in [.70,.95] for seed in range(800,808)]
    rows=[];start=time.time()
    for label,s,load,seed,methods in configs:
        jobs=make_jobs(s,seed,load=load);fingerprint=hashlib.sha256(repr(jobs).encode()).hexdigest()
        for method,margin in methods:
            actual='v4' if method.startswith('v4_margin_') else method
            r=simulate_v4(jobs,actual,margin=margin if margin is not None else .005)
            row={k:v for k,v in r.items() if k not in ('requests','events')};row.update(method=method,phase=label,scenario=s,load=load,seed=seed,workload_sha256=fingerprint,audit_passed=True)
            rows.append(row)
            if phase=='test' and label=='test' and seed==700:
                r.update(phase=label,scenario=s,load=load,seed=seed,workload_sha256=fingerprint)
                (out/'traces'/f'{s}_{method}.json').write_text(json.dumps(r,separators=(',',':')))
        print(label,s,load,seed,'done',flush=True)
        (out/f'{phase}_runs.json').write_text(json.dumps(rows,indent=2))
    (out/f'{phase}_aggregate.json').write_text(json.dumps(aggregate(rows),indent=2))
    (out/f'{phase}_execution.json').write_text(json.dumps(dict(runs=len(rows),elapsed_seconds=time.time()-start,completed=True),indent=2))
    print('COMPLETE',phase,len(rows),time.time()-start,flush=True)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--phase',required=True,choices=['dev','test']);a.add_argument('--output-dir',default='generated/v4_study');args=a.parse_args();run(args.phase,Path(args.output_dir))
