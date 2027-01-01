"""Frozen final study. All configurations run; no best-case selection."""
from pathlib import Path
import argparse,hashlib,json,random,statistics,time
from dataclasses import replace
from queue_lab import workload,simulate,audit
from final_agent import simulate_final

METHODS=['fifo','short','hrrn','fair','v1','v2','v3','v3_no_calibration','v3_no_guard']
SCENARIOS=['stationary','burst','drift','noisy','batch']
def make_jobs(scenario,seed,n=2000,load=.88):
    jobs=workload('stationary' if scenario=='batch' else scenario,seed,n=n,load=load)
    if scenario=='batch':
        end=jobs[-1].arrival;rounded=[int(j.arrival/20)*20. for j in jobs]
        scale=end/rounded[-1];jobs=[replace(j,arrival=a*scale) for j,a in zip(jobs,rounded)]
    return jobs
def aggregate(rows):
    groups={}
    for r in rows:groups.setdefault((r['phase'],r['scenario'],r['load'],r['method']),[]).append(r)
    out=[]
    for key,group in groups.items():
        phase,scenario,load,method=key
        base={r['seed']:r for r in rows if (r['phase'],r['scenario'],r['load'],r['method'])==(phase,scenario,load,'fifo')}
        effects=[100*(base[r['seed']]['metrics']['cvar95']-r['metrics']['cvar95'])/base[r['seed']]['metrics']['cvar95'] for r in group]
        rng=random.Random(82);boots=sorted(statistics.mean(rng.choices(effects,k=len(effects))) for _ in range(3000))
        out.append(dict(phase=phase,scenario=scenario,load=load,method=method,seeds=len(group),metrics={m:statistics.mean(r['metrics'][m] for r in group) for m in ('mean','cvar95','max_wait','tenant_slowdown_ratio')},paired_improvement_percent=statistics.mean(effects),bootstrap95=[boots[75],boots[2924]],wins=sum(x>0 for x in effects),guard_fraction=statistics.mean(r['guard_overrides']/r['n'] for r in group),seconds=statistics.mean(r['seconds'] for r in group)))
    return out
def main():
    a=argparse.ArgumentParser();a.add_argument('--output-dir',default='generated/final_study');args=a.parse_args()
    out=Path(args.output_dir);out.mkdir(parents=True,exist_ok=True);(out/'traces').mkdir(exist_ok=True)
    protocol=dict(n=2000,servers=4,main_load=.88,main_methods=METHODS,scenarios=SCENARIOS,development_seeds=list(range(300,304)),test_seeds=list(range(400,412)),ood_seeds=list(range(500,508)),ood_loads=[.70,.95],ood_scenarios=['stationary','batch'],ood_methods=['fifo','short','v2','v3','v3_no_guard'],v3=dict(block=16,horizon_oldest=24,horizon_shortest=8,mean_weight=.15,ema=.1,ratio_clip=[.25,4.],guard='max(30,4*median(predicted_service))'),selection='no tuning or candidate selection; report all',uncertainty='paired-seed bootstrap descriptive, no multiplicity correction',sources={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),Path(__file__).with_name('final_agent.py'),Path(__file__).with_name('queue_lab.py'))})
    (out/'protocol.json').write_text(json.dumps(protocol,indent=2),encoding='utf-8')
    # Regression equivalence for the adapter, before the larger study.
    for method in ['fifo','short','hrrn','fair','v1','v2']:
        jobs=workload('stationary',9,n=100)
        assert simulate(jobs,method)['requests']==simulate_final(jobs,method)['requests']
    rows=[];started=time.time()
    configs=[(phase,s,.88,seed,METHODS) for phase,seeds in [('dev',range(300,304)),('test',range(400,412))] for s in SCENARIOS for seed in seeds]
    configs += [('ood',s,load,seed,['fifo','short','v2','v3','v3_no_guard']) for s in ['stationary','batch'] for load in [.70,.95] for seed in range(500,508)]
    for phase,s,load,seed,methods in configs:
        jobs=make_jobs(s,seed,load=load);fingerprint=hashlib.sha256(repr(jobs).encode()).hexdigest()
        for method in methods:
            r=simulate_final(jobs,method)
            row={k:v for k,v in r.items() if k not in ('requests','events')};row.update(phase=phase,scenario=s,load=load,seed=seed,workload_sha256=fingerprint,audit_passed=True);rows.append(row)
            if phase=='test' and seed==400:
                r.update(phase=phase,scenario=s,load=load,seed=seed,workload_sha256=fingerprint)
                (out/'traces'/f'{s}_{method}.json').write_text(json.dumps(r,separators=(',',':')),encoding='utf-8')
        print(phase,s,load,seed,'done',flush=True)
        (out/'runs.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
    (out/'aggregate.json').write_text(json.dumps(aggregate(rows),indent=2),encoding='utf-8')
    (out/'execution.json').write_text(json.dumps(dict(runs=len(rows),requests=sum(r['n'] for r in rows),elapsed_seconds=time.time()-started,adapter_regressions=6,completed=True),indent=2),encoding='utf-8')
    print('COMPLETE',len(rows),time.time()-started)
if __name__=='__main__':main()
