"""Parametric small quadrotor. Local axes right +X, up +Y, forward -Z."""
import math
import numpy as np

def build():
    out=[]
    # Generic polymer shell, graphite, brushed metal, optical glass and running lights.
    graphite=(.10,.125,.155);black=(.035,.055,.068);metal=(.51,.57,.62)
    bright=(.90,.93,.97);glass=(.04,.24,.31);paint=(-1.,0.,0.)
    def solid(ps,faces,col,part=0):
        p=np.array(ps)
        for f in faces:
            face=p[list(f)]
            n=np.cross(face[1]-face[0],face[2]-face[0])
            n/=max(1e-9,np.linalg.norm(n))
            for i in range(2,len(face)):
                for v in (face[0],face[i-1],face[i]):
                    out.append((*v,*n,*col,part))
    def link(a,b,r1,r2,col,part=0,num=8):
        a,b=np.array(a),np.array(b)
        d=b-a;d=d/np.linalg.norm(d)
        x=np.cross(d,[0.,1,0] if abs(d[1])<.99 else [0.,0,1])
        x/=np.linalg.norm(x);y=np.cross(d,x)
        rims=[x*math.cos(i*math.tau/num)+y*math.sin(i*math.tau/num) for i in range(num)]
        vs=[p+t*r for p,r in ((a,r1),(b,r2)) for t in rims]
        faces=[[j,(j+1)%num,(j+1)%num+num,j+num] for j in range(num)]
        solid(vs,faces+[list(reversed(range(num))),list(range(num,2*num))],col,part)
    def shell(center,dims,col,part=0,taper=.8):
        dx,dy,dz=np.array(dims)*.5
        rings=[(-1,.8),(-.6,1),(.55,1),(1,taper)]
        polygon=[(1,-.66),(.68,-1),(-.67,-1),(-1,-.66),(-1,.68),(-.69,1),(.69,1),(1,.68)]
        pts=[np.array(center)+[dx*x*r,dy*h,dz*z*r] for h,r in rings for x,z in polygon]
        faces=[[k*8+j,k*8+(j+1)%8,(k+1)*8+(j+1)%8,(k+1)*8+j] for j in range(8) for k in range(3)]
        solid(pts,faces+[list(reversed(range(8))),list(range(24,32))],col,part)
    # Broad fuselage, faceted battery cover, ventral chassis, vents, navigation stripe.
    shell((0,0,0),(.191,.099,.259),paint)
    shell((0,-.043,.019),(.154,.036,.182),graphite)
    shell((0,.052,.019),(.136,.027,.153),paint)
    shell((0,.066,.011),(.028,.004,.099),bright)
    for k in range(3):
        shell((0,.052,.097+k*.008),(.078,.007,.003),black)
    # Recessed stereo range sensors on the forward ridge and rear battery latch.
    shell((0.,.005,.126),(.094,.022,.011),graphite)
    shell((0.,.006,.132),(.073,.008,.005),metal)
    for sign in (-1.,1.):
        x=sign*.047
        link((x,.018,-.123),(x,.018,-.135),.013,.013,graphite,num=12)
        link((x,.018,-.135),(x,.018,-.1365),.008,.008,glass,num=12)
        link((x,.018,-.1365),(x,.018,-.137),.005,.005,black)
        link((x-.001,.021,-.137),(x-.001,.021,-.1373),.0016,.0016,bright)
        shell((sign*.096,-.003,.005),(.006,.012,.126),graphite)
        for i in range(5):
            shell((sign*.0975,.015,.031-.014*i),(.004,.014,.0065),graphite)
        shell((sign*.086,.035,-.045),(.009,.008,.054),bright)
    for j,(x,z) in enumerate([(-.157,-.157),(.157,-.157),(-.157,.157),(.157,.157)]):
        # Arm, carbon-fibre sleeve, motor winding, end caps.
        link((.25*x,-.008,.3*z),(x,.025,z),.029,.021,paint)
        link((.71*x,.012,.73*z),(.82*x,.018,.835*z),.025,.024,graphite)
        def motor(lo,hi,r,color):
            link((x,lo,z),(x,hi,z),r,r,color,num=12)
        motor(-.007,.033,.032,paint);motor(.032,.05,.028,graphite)
        motor(.05,.056,.026,metal);motor(.056,.063,.024,paint)
        motor(.063,.073,.009,graphite);motor(.073,.083,.008,metal)
        motor(.081,.085,.005,black)
        motor(-.012,-.005,.025,bright)
        motor(-.015,-.012,.022,graphite)
        # Two opposing cambered blades. Each pair rotates around its own shaft.
        for sign in (-1,1):
            path=[(.008,.006,.071),(.044,.017,.069),(.125,.004,.07),(.153,-.004,.074),(.148,-.012,.075),(.053,-.006,.073),(.008,-.005,.072)]
            vs=[(x+sign*u,v,z+sign*w) for u,w,v in path]
            solid(vs,[[0,1,2,5,6],[2,3,4,5]],graphite,j+1)
            solid([(x+sign*u,v+.0007,z+sign*w) for u,w,v in [(.132,.002,.071),(.148,-.002,.073),(.147,-.012,.075),(.132,-.010,.074)]],[[0,1,2,3]],bright,j+1)
        # Canted landing strut and skid.
        link((.61*x,-.005,.52*z),(.74*x,-.127,.71*z),.009,.005,graphite)
        link((.74*x,-.127,.60*z),(.74*x,-.127,.84*z),.007,.007,black)
    # Both gimbals have their own optical axes. Part pivots are also exposed below.
    for part,(x,y,z) in [(5,FRONT),(6,DOWN)]:
        link((x,y+.031,z+.020),(x,y,z),.020,.024,graphite)
        shell((x,y,z),(.074,.053,.050),graphite,part)
        for dz,r,c in [(.023,.025,metal),(.030,.022,black),(.035,.017,glass),(.037,.010,black)]:
            link((x,y,z-dz),(x,y,z-dz-.006),r,r,c,part,num=16)
    return np.array(out,'f4')
FRONT=(0.,-.023,-.122)
DOWN=(0.,-.075,.01)
