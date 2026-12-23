"""Shared RGB-D buffer layout. Only intensity and depth are shared."""
import os,mmap,json,sys
import numpy as np
def mapped(n,name):
    m=mmap.mmap(-1,64*n*n*5,tagname=name)
    return m,np.ndarray((64,n,n,3),np.uint8,m),np.ndarray((64,n,n),np.uint16,m,64*n*n*3)
def encode(v):
    return json.dumps(v,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()+b'\n'
def send(value):
    sys.stdout.buffer.write(encode(value));sys.stdout.buffer.flush()
def log(value):
    sys.stderr.write(str(value)+'\n');sys.stderr.flush()
