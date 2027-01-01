"""Numerically equivalent cached execution; scientific protocol stays unchanged."""
import argparse,hashlib,json
from pathlib import Path
import fast_v4
from run_v4 import run
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--phase',required=True,choices=['dev','test']);p.add_argument('--output-dir',default='generated/v4_study');a=p.parse_args()
    out=Path(a.output_dir);out.mkdir(parents=True,exist_ok=True)
    info={'cache_equivalence':'test_v4.py checks exact forecasts, requests, metrics and events',
          'sources':{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in [Path(__file__),Path(__file__).with_name('fast_v4.py')]}}
    (out/'cache_protocol.json').write_text(json.dumps(info,indent=2))
    fast_v4.enable();run(a.phase,out)
