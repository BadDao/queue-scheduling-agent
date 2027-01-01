"""Fresh execution with exact arithmetic/cache speedups, without checkpoint reuse."""
from pathlib import Path
import argparse,hashlib,json
import run_v4,resume_v4
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--phase',required=True,choices=['dev','test']);p.add_argument('--output-dir',default='generated/v4_study');a=p.parse_args()
    out=Path(a.output_dir);out.mkdir(parents=True,exist_ok=True);root=Path(__file__).resolve().parent
    checked=resume_v4.check_equivalence()
    cache={'cache_equivalence':'test_v4.py checks exact forecasts, requests, metrics and events','sources':{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in [root/'fast_v4.py',root/'run_v4_fast.py']}}
    (out/'cache_protocol.json').write_text(json.dumps(cache,indent=2))
    (out/'exact_mean_protocol.json').write_text(json.dumps(dict(checks=checked,reused_runs=0,source_sha256=hashlib.sha256((root/'resume_v4.py').read_bytes()).hexdigest(),wrapper_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),implementation='exact binary-rational mean; cached quantiles'),indent=2))
    run_v4.run(a.phase,out)
