"""Synthetic TIFF/DNG fixtures shaped like CHDK's IFD0 + CFA SubIFD.

Not a capture, calibration measurement, or Canon firmware dump.
"""
import struct
from pathlib import Path
import numpy as np

MATRIX=(6602,-841,-939,-4472,12458,2247,-975,2039,6148)  # upstream EOS M fixture matrix


def write_dng(path,raw,bits=12,big=False,crop=None,black=128,white=4095,orientation=1,
              matrix=MATRIX,wb=(2,1,1.5),opcode=False):
    raw=np.asarray(raw,dtype=np.uint16); h,w=raw.shape
    assert w%2==0
    order='>' if big else '<'
    if bits==12:
        pair=raw.reshape(-1,2); packed=np.empty((pair.shape[0],3),np.uint8)
        packed[:,0]=pair[:,0]>>4; packed[:,1]=((pair[:,0]&15)<<4)|(pair[:,1]>>8); packed[:,2]=pair[:,1]&255
        data=packed.tobytes()
    else: data=raw.astype(order+'u2').tobytes()
    def ints(t,values):
        if not isinstance(values,(tuple,list)): values=(values,)
        return len(values),struct.pack(order+{1:'B',3:'H',4:'I'}[t]*len(values),*values)
    def rationals(values,signed=False):
        fmt='ii' if signed else 'II'
        return len(values),b''.join(struct.pack(order+fmt,*x) for x in values)
    root={0x100:(4,*ints(4,16)),0x101:(4,*ints(4,16)),0x102:(3,*ints(3,(8,8,8))),
          0x103:(3,*ints(3,1)),0x106:(3,*ints(3,2)),0x111:(4,*ints(4,0)),0x112:(3,*ints(3,orientation)),
          0x115:(3,*ints(3,3)),0x116:(4,*ints(4,16)),0x117:(4,*ints(4,768)),
          0x14a:(4,*ints(4,0)),0xc612:(1,*ints(1,(1,3,0,0))),
          0xc621:(10,*rationals([(v,10000) for v in matrix],True)),0xc65a:(3,*ints(3,21)),
          0xc628:(5,*rationals([(int(10000/v),10000) for v in wb]))}
    model=b'Canon PowerShot ELPH 360 HS\0'
    root[0x10f]=(2,6,b'Canon\0'); root[0x110]=(2,len(model),model); root[0xc614]=(2,len(model),model)
    if crop is None: crop=(0,0,w,h)
    x,y,cw,ch=crop
    cfa={0xfe:(4,*ints(4,0)),0x100:(4,*ints(4,w)),0x101:(4,*ints(4,h)),0x102:(3,*ints(3,bits)),
         0x103:(3,*ints(3,1)),0x106:(3,*ints(3,0x8023)),0x111:(4,*ints(4,0)),
         0x115:(3,*ints(3,1)),0x116:(4,*ints(4,h)),0x117:(4,*ints(4,len(data))),
         0x828d:(3,*ints(3,(2,2))),0x828e:(1,*ints(1,(0,1,1,2))),
         0xc61a:(5,*rationals([(int(black*16),16)])),0xc61d:(4,*ints(4,white)),
         0xc61f:(4,*ints(4,(0,0))),0xc620:(4,*ints(4,(cw,ch))),0xc68d:(4,*ints(4,(y,x,y+ch,x+cw)))}
    if opcode:
        b=struct.pack('>7I',1,4,0x01030000,1,8,0,0); cfa[0xc740]=(7,len(b),b)
    root_at=8; raw_at=root_at+2+12*len(root)+4
    extra_at=raw_at+2+12*len(cfa)+4
    extra=bytearray(); directories=[]; locations={}
    for name,at,tags in [('root',root_at,root),('raw',raw_at,cfa)]:
        b=bytearray(struct.pack(order+'H',len(tags)))
        for tag,(typ,count,val) in sorted(tags.items()):
            loc=at+len(b); locations[(name,tag)]=loc
            if name=='root' and tag==0x14a: val=struct.pack(order+'I',raw_at)
            value_at=loc+8
            if len(val)>4:
                value_at=extra_at+len(extra); v=struct.pack(order+'I',value_at); extra+=val
                if len(extra)%2: extra+=b'\0'
            else: v=val.ljust(4,b'\0')
            locations[(name,tag,'value')]=value_at
            b+=struct.pack(order+'HHI',tag,typ,count)+v
        b+=struct.pack(order+'I',0); directories.append(b)
    offset=extra_at+len(extra)+768
    for name,at,b in [('root',root_at,directories[0]),('raw',raw_at,directories[1])]:
        loc=locations[(name,0x111)]-at+8
        b[loc:loc+4]=struct.pack(order+'I',offset-768 if name=='root' else offset)
    header=(b'MM' if big else b'II')+struct.pack(order+'HI',42,root_at)
    Path(path).write_bytes(header+directories[0]+directories[1]+extra+bytes(768)+data)
    return locations
