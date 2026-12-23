"""Stationary memory for the reporting subscriber. No map objects or scene identifiers."""
from refinement import Merge
from tracks import Bank, sep
import numpy as np

class Stable(Merge):
    def __init__(self,merge=True,adaptive=True):
        super().__init__(adaptive)
        self.merge=merge
        self.anchors={}
    def gate(self,a,t):
        if a.id in self.anchors:return self.anchors[a.id],1.85
        if not a.moving and t-a.t>1.:return a.x,2.4
        return super().gate(a,t)
    def horizon(self,a):
        if a.id in self.anchors:return 60.
        return super().horizon(a)
    def update(self,t,items):
        rows=super().update(t,items) if self.merge else Bank.update(self,t,items)
        for key in list(self.anchors):
            if key not in self.all:self.anchors.pop(key)
        for row in rows:
            a=self.all[row['track']]
            if a.moving or len(a.h)<4 or a.strong<2:
                self.anchors.pop(a.id,None)
                continue
            first=a.h[0][1]
            if any(sep(first,x)>1.1 for _,x in a.h):
                self.anchors.pop(a.id,None)
                continue
            self.anchors[a.id]=np.mean([x for _,x in a.h],axis=0)
        return rows
