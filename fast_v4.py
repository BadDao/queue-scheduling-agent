"""Exact cache of forecast ratios; no change to the V4 decision rule."""
import v4_agent
from queue_lab import quantile

OriginalPlanner=v4_agent.LocalPlanner
class CachedPlanner(OriginalPlanner):
    def __init__(self,method='v4',margin=.005):
        super().__init__(method,margin);self.cached=[None,None,None]
    def complete(self,j,service,response):
        super().complete(j,service,response);self.cached[self.bucket(j.estimate)]=None
    def predictions(self,j):
        bucket=self.bucket(j.estimate)
        if self.cached[bucket] is None:
            history=self.memory[bucket];weight=len(history)/(len(history)+20.)
            qs=(.2,.5,.8) if self.method!='v4_no_uncertainty' else (.5,)*3
            prior=(.8,1.,1.3) if self.method!='v4_no_uncertainty' else (1.,)*3
            self.cached[bucket]=[(1-weight)*p+weight*(quantile(history,q) if history else p) for p,q in zip(prior,qs)]
        return [max(.1,j.estimate*r) for r in self.cached[bucket]]

def enable():v4_agent.LocalPlanner=CachedPlanner
