"""Audit the V4 held-out study, provenance, pairing and accepted decisions."""
from pathlib import Path
import argparse,hashlib,json,statistics
from queue_lab import audit,metrics
ROOT=Path(__file__).resolve().parent
def verify(path):
    p=json.loads((path/'protocol.json').read_text());c=json.loads((path/'locked_choice.json').read_text());dev=json.loads((path/'dev_aggregate.json').read_text())
    assert max((statistics.mean(x['paired_improvement_percent'] for x in dev if x['method']==f'v4_margin_{m}'),m) for m in p['margins'])[1]==c['margin']
    seeds=[set(p[k]) for k in ('development_seeds','test_seeds','ood_seeds')]
    assert not(seeds[0]&seeds[1] or seeds[0]&seeds[2] or seeds[1]&seeds[2])
    for name,h in p['sources'].items():assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==h,name
    cache=json.loads((path/'cache_protocol.json').read_text())
    for name,h in cache['sources'].items():assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==h,name
    if (path/'exact_mean_protocol.json').exists():
        exact=json.loads((path/'exact_mean_protocol.json').read_text())
        assert hashlib.sha256((ROOT/'resume_v4.py').read_bytes()).hexdigest()==exact['source_sha256']
        if 'wrapper_sha256' in exact:assert hashlib.sha256((ROOT/'run_v4_exact.py').read_bytes()).hexdigest()==exact['wrapper_sha256']
    total=0;groups={}
    for phase,n in [('dev',120),('test',596)]:
        rows=json.loads((path/f'{phase}_runs.json').read_text());assert len(rows)==n
        total+=len(rows)
        for r in rows:
            assert r['audit_passed'] and r['n']==2000
            key=(r['phase'],r['scenario'],r['load'],r['seed']);groups.setdefault(key,[]).append(r)
    for rows in groups.values():
        assert len({r['workload_sha256'] for r in rows})==1
        assert len({r['method'] for r in rows})==len(rows)
    traces=list((path/'traces').glob('*.json'));assert len(traces)==25
    accepted=0
    for f in traces:
        r=json.loads(f.read_text());assert audit(r)
        m=metrics(r['requests'],max(j['arrival'] for j in r['requests']),sum(j['service'] for j in r['requests']),r['servers'])
        assert m==r['metrics']
        if r['method'].startswith('v4'):
            changes=sum(j['tool']=='local' for j in r['requests']);assert changes==r['local_changes']
            for e in r['events']:
                if e['selected']!=e['head']:
                    d=next(d for d in e['candidates'] if d['request']==e['selected'])
                    assert min(d['scenario_gains'])>c['margin'] and d['mean_ok']
                    if r['method']!='v4_no_wait_gate':assert d['wait_ok']
                    accepted+=1
    extra=path/'staggered';extra_runs=0
    if (extra/'runs.json').exists():
        er=json.loads((extra/'runs.json').read_text());assert len(er)==60;extra_runs=len(er)
        ep=json.loads((extra/'protocol.json').read_text())
        for name,h in ep['sources'].items():assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==h,name
        for seed in ep['seeds']:
            group=[r for r in er if r['seed']==seed]
            assert len(group)==3 and len({r['workload_sha256'] for r in group})==1
        for f in extra.glob('trace_*.json'):assert audit(json.loads(f.read_text()))
    return dict(passed=True,runs=total,exploratory_runs=extra_runs,paired_workloads=len(groups),traces=len(traces),accepted_events_audited=accepted,margin=c['margin'],cache_source_hashes_verified=True)
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--results-dir',default=str(ROOT/'v4_results'));args=a.parse_args();path=Path(args.results_dir)
    report=verify(path);(path/'verification.json').write_text(json.dumps(report,indent=2));print(report)
