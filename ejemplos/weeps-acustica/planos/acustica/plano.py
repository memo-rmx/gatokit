"""A full acoustic strum crosses different strings while the singing rests."""
from pathlib import Path
import json
import cv2
import numpy as np

HERE=Path(__file__).resolve().parent
TIP=np.float64([629.,720.5])
ELBOW=np.float32([-30.,345.])

def ease(t):
    t=np.clip(t,0,1)
    return t*t*(3-2*t)

def vertices(points):
    return np.int32(np.rint(4*np.float32(points)))


class Acustica:
    def __init__(self):
        self.a=cv2.imread(str(HERE/'mano.png'))
        self.base=cv2.imread(str(HERE/'madera.png'))
        if self.a is None or self.base is None: raise FileNotFoundError(HERE)
        h,w=self.a.shape[:2]
        if (h,w)!=(1672,941):raise ValueError('Mapa macro de 941 x 1672')
        if self.base.shape!=self.a.shape:self.base=cv2.resize(self.base,(w,h),interpolation=cv2.INTER_AREA)
        outside=[(-8,202),(16,205),(42,212),(59,224),(71,241),(77,255),(81,267),
                 (117,295),(143,317),(170,342),(185,359),(196,377),
                 (202,390),(197,409),(191,423),(181,435),
                 (192,437),(210,449),(238,461),(266,476),(288,491),
                 (317,506),(338,522),(361,535),(389,547),(422,558),
                 (451,568),(483,582),(509,595),(534,610),(550,626),
                 (559,640),(572,653),(584,666),(599,677),(606,687),
                 (611,696),(609,704),(605,708),(615,713),(629,718),
                 (631,723),(624,724),(604,718),(600,729),(598,742),
                 (591,755),(578,768),(567,780),(558,792),(553,806),
                 (543,816),(533,822),(518,825),(504,825),(497,833),
                 (486,839),(471,842),(459,840),(452,844),(439,849),
                 (427,844),(415,837),(403,831),(392,819),(376,808),
                 (365,796),(346,779),(331,761),(315,737),(302,721),
                 (283,707),(255,694),(223,679),(198,669),(169,657),
                 (139,645),(111,631),(85,619),(56,605),(34,593),
                 (10,580),(-6,569)]
        hard=np.zeros((h,w),np.uint8)
        cv2.fillPoly(hard,[vertices(outside)],255,cv2.LINE_AA,shift=2)
        # Sliver of sound hole between thumb and the folded index. It must
        # reveal real moving-string pixels even on the reverse stroke.
        hole=[(468,645),(487,654),(508,662),(523,669),(538,685),(559,700),
              (581,708),(566,709),(549,705),(528,696),(510,682),(493,672),
              (477,656)]
        cv2.fillPoly(hard,[vertices(hole)],0,cv2.LINE_AA,shift=2)
        co=cv2.dilate(hard,np.ones((19,19),np.uint8))
        ci=cv2.erode(hard,np.ones((15,15),np.uint8))
        mask=np.where(hard>128,cv2.GC_PR_FGD,cv2.GC_PR_BGD).astype(np.uint8)
        mask[co==0]=cv2.GC_BGD;mask[ci==255]=cv2.GC_FGD
        # Ivory plectrum is smaller than the radius of the hair matte.
        cv2.fillPoly(mask,[vertices([(595,710),(603,710),(626,719.6),(623,721.)])],
                      cv2.GC_FGD,cv2.LINE_8,shift=2)
        region=np.s_[145:1040,0:723]
        mr=mask[region].copy()
        cv2.setRNGSeed(68)
        cv2.grabCut(self.a[region],mr,None,np.zeros((1,65)),np.zeros((1,65)),4,
                    cv2.GC_INIT_WITH_MASK)
        alpha=cv2.GaussianBlur(np.float32(mr%2),(0,0),.65)
        self.fg=np.dstack((self.a[region].astype(np.float32)*alpha[:,:,None],alpha))
        self.alpha=alpha;self.roi=region
        self.y,self.x=np.indices(alpha.shape,np.float32);self.y+=145
        self.shutter_weight=ease((self.x+.26*(self.y-479.)-46.)/401.)[:,:,None]
        data=json.loads((HERE.parent/'george/expresion-y-pulso.json').read_text())
        self.tempo=np.asarray(data['tempo'])
        self.weights=np.asarray(data['ataque_acustico_relativo'])
        self.prepare_wood()

    def prepare_wood(self):
        # The six native strings are sampled on either side of the hole. The
        # sounding length starts at the saddle; pin, bridge and fretboard stay put.
        xgrid=np.float32([335,390,500,575,625,700,770,840,935,941])
        samples=np.float32([
            [695,689,679,672,666,657,649,640,629,628],
            [733,726,712,703,697,687,677,668,655,654],
            [771,761,744,733,726,715,705,695,683,682],
            [809,798,777,764,756,744,734,724,710,709],
            [843,833,810,795,787,775,764,752,737,736],
            [878,867,845,829,820,806,793,781,763,762],
        ])
        self.wire_x=np.arange(335,941,dtype=np.float32)
        self.wire_y=np.float32([np.interp(self.wire_x,xgrid,s) for s in samples])
        self.integer_x=np.int32(self.wire_x)
        # Exact contact times are subframes. Which wire releases first changes
        # with the direction of travel, including on quieter return strokes.
        ts=np.arange(204.,273.,.0625)
        tips=np.asarray([self.tip(t) for t in ts])
        self.crossings=[]
        for s in samples:
            delta=tips[:,1]-np.interp(tips[:,0],xgrid,s)
            ids=np.flatnonzero(delta[:-1]*delta[1:]<0)
            hits=[ts[i]-.0625*delta[i]/(delta[i+1]-delta[i]) for i in ids]
            direction=[float(np.sign(delta[i+1]-delta[i])) for i in ids]
            self.crossings.append(list(zip(hits,direction)))

    def motion(self,f):
        q=self.tempo[:,0]
        phase=np.interp(f,q,np.arange(len(q)))
        angle=phase*2*np.pi
        gain=np.interp(f,q,.67+.17*self.weights+.14*self.tempo[:,1])
        # Six wires span 157 px at the plectrum. The attack sweeps in the
        # middle of the quarter while the quick return is lifted at the wrist.
        travel=np.sin(angle)+.115*np.sin(2*angle+.15)
        return .042+.17*travel*(.73+.39*gain),.045*np.cos(angle-.18)*gain,phase

    @staticmethod
    def rotations(px,py,angle,wrist_angle,sign):
        # The coat above the joint remains attached. Forearm reaches the
        # note before the fingers relax through the trailing arc.
        progress=ease((px+(.29*(py-325))-7.)/180.)
        pivot=ease(((px-366.)+.36*(py-547))/165.)
        w=np.float32(angle*sign)*progress
        co,si=np.cos(w),np.sin(w)
        x0=px-ELBOW[0];y0=py-ELBOW[1]
        x1=ELBOW[0]+co*x0-si*y0;y1=ELBOW[1]+si*x0+co*y0
        v=np.float32(sign*wrist_angle)*pivot
        cv,sv=np.cos(v),np.sin(v)
        wx=x1-(ELBOW[0]+co*(401.-ELBOW[0])-si*(555.-ELBOW[1]))
        wy=y1-(ELBOW[1]+si*(401.-ELBOW[0])+co*(555.-ELBOW[1]))
        dx=x1+(cv-1.)*wx-sv*wy-px
        dy=y1+sv*wx+(cv-1.)*wy-py
        return dx,dy

    def tip(self,f):
        angle,wrist,_=self.motion(f)
        dx,dy=self.rotations(*TIP,angle,wrist,1.)
        return TIP+[dx,dy]

    def render(self,f):
        angle,wrist,_=self.motion(f)
        # Evaluate one inverse map for fur, cuff and pick, including the edge.
        x,y=self.x,self.y
        dx,dy=self.rotations(x,y,angle,wrist,-1.)
        px=np.float32(x+dx);py=np.float32(y+dy)
        for _ in range(2):
            dx,dy=self.rotations(px,py,angle,wrist,1.)
            px=np.float32(x-dx);py=np.float32(y-dy)
        moved=cv2.remap(self.fg,px,py-145,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
        # Integrate a short physical shutter on fast downstrokes. Blur only
        # moving fur and pick; the neck, wood, pins and room remain sharp.
        dx,dy=(self.tip(f+.105)-self.tip(f-.105))*.5
        half=int(np.ceil(max(abs(dx),abs(dy))))+1
        if half>2:
            kernel=np.zeros((2*half+1,2*half+1),np.uint8)
            start=(round((half-dx)*16),round((half-dy)*16))
            end=(round((half+dx)*16),round((half+dy)*16))
            cv2.line(kernel,start,end,255,1,cv2.LINE_AA,shift=4)
            kernel=kernel.astype(np.float32)/kernel.sum()
            optical=cv2.filter2D(moved,-1,kernel,borderType=cv2.BORDER_REPLICATE)
            moved+=(optical-moved)*self.shutter_weight
        out=self.strings(f)
        support=moved[:,:,3]
        cast=cv2.warpAffine(support,np.float32([[1,0,4],[0,1,11]]),(support.shape[1],support.shape[0]))
        cast=cv2.GaussianBlur(cast,(0,0),9.)
        wood=out[self.roi].astype(np.float32)*(1.-.29*cast[:,:,None])
        out[self.roi]=np.uint8(np.clip(moved[:,:,:3]+wood*(1-support[:,:,None]),0,255))
        return out

    def strings(self,f):
        out=self.base.copy()
        for i,axis in enumerate(self.wire_y):
            amplitude=0.
            for hit,d in self.crossings[i]:
                age=f-hit
                if -1.1<age<0:
                    amplitude+=d*ease((age+1.1)/1.1)*1.3
                elif 0<=age<7:
                    amplitude+=d*np.exp(-age/2.1)*np.cos(age*2.63)*(1.18 if d>0 else .75)
            if abs(amplitude)<.045:continue
            origin=328.+i*4
            rel=np.clip((self.wire_x-origin)/(1136.-origin),0,1)
            disp=np.float32(amplitude*np.sin(np.pi*rel))
            center=np.floor(axis).astype(np.int32)
            dx=self.integer_x
            for off in range(-5,6):
                y=center+off
                most=(y-axis).astype(np.float32)
                offset=disp*np.exp(-.5*(most/2.2)**2)
                src=y-offset;at=np.floor(src).astype(np.int32);u=(src-at)[:,None]
                color=self.base[at,dx]*(1-u)+self.base[at+1,dx]*u
                out[y,dx]=np.uint8(np.rint(color))
        return out
