"""Public flight-volume check. Never consumes the opposing team's data."""
import math
def inside(point,bounds,margin=1.):
    x,y,z=point
    return (bounds[0]-margin<=x<=bounds[1]+margin and bounds[2]-margin<=y<=bounds[3]+margin
            and bounds[4]-margin<=z<=bounds[5]+margin)
def filtered(raw,bounds,archive):
    def detect(view,rgb,depth):
        candidates=raw(view,rgb,depth)
        keep=[]
        for d in candidates:
            if inside(d['xyz'],bounds):keep.append(d)
            else:archive.append(dict(frame=view['frame'],i=view['i'],t=view['t'],cam=view['cam'],measurement=d))
        return keep
    return detect
