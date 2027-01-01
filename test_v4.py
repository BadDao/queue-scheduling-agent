"""Meaningful V4 information-boundary, fallback and cache-equivalence checks."""
import unittest
from queue_lab import Visible,workload
from final_agent import simulate_final
import v4_agent
from fast_v4 import CachedPlanner,OriginalPlanner

class Checks(unittest.TestCase):
    def test_cache_equivalence(self):
        for mode in ('v4','v4_no_uncertainty'):
            a=OriginalPlanner(mode);b=CachedPlanner(mode)
            for i in range(150):
                j=Visible(i,i/2,i%3,[.1,1,3,9,15][i%5]);service=j.estimate*(1+(i%7)/3)
                self.assertEqual(a.predictions(j),b.predictions(j))
                a.complete(j,service,service+2);b.complete(j,service,service+2)
                self.assertEqual(a.predictions(j),b.predictions(j))
    def test_strict_fallback(self):
        jobs=workload('burst',604,n=200)
        baseline=simulate_final(jobs,'fifo');r=v4_agent.simulate_v4(jobs,margin=100.)
        self.assertEqual(baseline['requests'],r['requests'])
        self.assertEqual(r['local_changes'],0)
    def test_bypass_limit(self):
        a=OriginalPlanner();p=[Visible(0,0,0,2),Visible(1,0,1,1)]
        a.head=0;a.bypass=2
        self.assertEqual(a.choose(p,10,[],1),(0,'fifo'))
    def test_public_interface(self):
        j=Visible(0,0,0,2);self.assertFalse(hasattr(j,'service'))
        a=OriginalPlanner();self.assertEqual(a.choose([j],0,[]),(0,'fifo'))
        self.assertEqual([len(h) for h in a.memory],[0,0,0])
    def test_trace_decision_gates(self):
        r=v4_agent.simulate_v4(workload('stationary',602,n=200))
        for e in r['events']:
            if e['selected']!=e['head']:
                d=next(c for c in e['candidates'] if c['request']==e['selected'])
                self.assertTrue(d['wait_ok'] and d['mean_ok'])
                self.assertGreater(min(d['scenario_gains']),e['margin'])
    def test_simulator_cache_equivalence(self):
        jobs=workload('stationary',603,n=300)
        try:
            v4_agent.LocalPlanner=OriginalPlanner;a=v4_agent.simulate_v4(jobs)
            v4_agent.LocalPlanner=CachedPlanner;b=v4_agent.simulate_v4(jobs)
            for key in ('requests','metrics','events','local_changes'):self.assertEqual(a[key],b[key])
        finally:v4_agent.LocalPlanner=OriginalPlanner

if __name__=='__main__':unittest.main(verbosity=2)
