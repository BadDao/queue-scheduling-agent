"""Hand-constructed mechanism example, separate from all random-study claims."""
from pathlib import Path
import argparse,json
from queue_lab import Request
from v4_agent import simulate_v4
import fast_v4
def main():
    p=argparse.ArgumentParser();p.add_argument('--output-dir',default='generated/mechanism_example');args=p.parse_args()
    fast_v4.enable();out=Path(args.output_dir);out.mkdir(parents=True,exist_ok=True)
    jobs=[Request(0,0.,0,1.7,1.7),Request(1,0.,1,1.7,1.7),Request(2,0.,2,1.7,1.7),Request(3,0.,0,1.,1.),Request(4,.5,1,1.,1.),Request(5,.6,2,12.,12.)]
    results={m:simulate_v4(jobs,m,margin=.005) for m in ('fifo','v4')}
    for m,r in results.items():(out/(m+'.json')).write_text(json.dumps(r,indent=2))
    assert results['v4']['metrics']['cvar95']<results['fifo']['metrics']['cvar95']
    summary=dict(purpose='constructed explanatory instance; not an independent random-study sample',n=6,services_exactly_estimated=True,no_load_calibration=True,margin=.005,
                 improvement_percent=100*(13.1-12.4)/13.1,
                 caveats=['six-job CVaR95 equals max response','maximum waiting rises 1.1 to 1.2','tenant proxy F rises 1.25 to 1.6','offered load is not the random-study load 0.88'])
    (out/'protocol.json').write_text(json.dumps(summary,indent=2));print(summary)
if __name__=='__main__':main()
