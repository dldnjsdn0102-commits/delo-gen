import bpy,sys,math,random,os
import numpy as np
from mathutils import Vector
W,H,S=int(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]);FR=eval(sys.argv[4]);OUT=sys.argv[5];FPS=12
bpy.ops.wm.read_factory_settings(use_empty=True);sc=bpy.context.scene;random.seed(5);rng=np.random.default_rng(5)
def lin(h):return tuple(((v/12.92) if v<=.04045 else ((v+.055)/1.055)**2.4) for v in(int(h[k:k+2],16)/255 for k in(1,3,5)))
MT={}
def M(c,e=0,ec=None):
    k=(c,e)
    if k in MT:return MT[k]
    m=bpy.data.materials.new(c);m.use_nodes=True;p=m.node_tree.nodes['Principled BSDF'];p.inputs['Base Color'].default_value=(*lin(c),1);p.inputs['Roughness'].default_value=1;p.inputs['Specular IOR Level'].default_value=0
    if e:p.inputs['Emission Color'].default_value=(*lin(ec or c),1);p.inputs['Emission Strength'].default_value=e
    MT[k]=m;return m
def add(n,v,f,m,loc=(0,0,0),smooth=False,par=None):
    me=bpy.data.meshes.new(n);me.from_pydata([tuple(map(float,q)) for q in v],[],f);me.materials.append(m)
    if smooth:me.polygons.foreach_set('use_smooth',[True]*len(me.polygons))
    o=bpy.data.objects.new(n,me);sc.collection.objects.link(o);o.location=loc;o.parent=par;return o
BF=[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]
def box(c,s,m,rot=0,par=None):
    v=[(x*s[0]/2,y*s[1]/2,z*s[2]/2) for x in(-1,1) for y in(-1,1) for z in(-1,1)];o=add('b',v,BF,m,c,par=par);o.rotation_euler[2]=rot;return o
def grid(fn,nu,nv,m,smooth=True,**k):
    v=[fn(i/nu,j/nv) for j in range(nv+1) for i in range(nu+1)];f=[(j*(nu+1)+i,j*(nu+1)+i+1,(j+1)*(nu+1)+i+1,(j+1)*(nu+1)+i) for j in range(nv) for i in range(nu)];return add('g',v,f,m,smooth=smooth,**k)
def lathe(prof,m,seg=40,wob=None,**k):
    v=[]
    for r,z in prof:
        for i in range(seg):
            a=i/seg*2*math.pi;q=r*(1+(wob(a,z) if wob else 0));v.append((q*math.cos(a),q*math.sin(a),z))
    f=[(j*seg+i,j*seg+(i+1)%seg,(j+1)*seg+(i+1)%seg,(j+1)*seg+i) for j in range(len(prof)-1) for i in range(seg)];return add('l',v,f,m,smooth=True,**k)
def cyl(a,b,r,m,seg=12,par=None):
    a,b=Vector(a),Vector(b);d=b-a;q=d.to_track_quat('Z','Y');v=[];
    for z in(0,d.length):
        for i in range(seg):v.append(tuple(a+q@Vector((r*math.cos(i/seg*6.2832),r*math.sin(i/seg*6.2832),z))))
    return add('c',v,[(i,(i+1)%seg,seg+(i+1)%seg,seg+i) for i in range(seg)]+[tuple(range(seg)),tuple(range(seg,2*seg))],m,smooth=False,par=par)
# 지붕: 가운데 (cx,cy), 처마 높이 z, 폭 w, 앞뒤 깊이 d, 높이 h
def roof(cx,cy,z,w,d,h,lift=.55,snow=1):
    nt=int(w/.2)
    def fn(sg,off=0,vm=1,tile=1):
        def g(u,v):
            q=v*vm;x=(u-.5)*w*(1-.10*(1-q));e=abs(2*u-1);zz=z+h*(1-q)**1.45+lift*(e**4)*(q**2)
            t=.055*abs(math.sin(u*nt*math.pi)) if tile else 0
            if not tile:zz+=off*(1-max(0,(v-.8)/.2)**2)*(.75+.35*math.sin(u*37+sg)*math.sin(u*13));
            return (cx+x,cy+sg*q*d/2,zz+t)
        return g
    for sg in(-1,1):
        grid(fn(sg),nt*8,14,M('#3b4a63'))
        if snow:
            vm=.62
            base=fn(sg,.13,1,0)
            def sfn(u,v):
                lim=vm+.13*math.sin(u*21+sg*2)+.08*math.sin(u*53)+.05*math.sin(u*97)
                q=v*lim;x=(u-.5)*w*(1-.10*(1-q));e=abs(2*u-1);zz=z+h*(1-q)**1.45+lift*(e**4)*(q**2)
                return (cx+x,cy+sg*q*d/2,zz+.05+.13*math.sqrt(max(0,1-v**4)))
            grid(sfn,160,14,M('#eef4ff'))
    cyl((cx-w*.46,cy,z+h+.12),(cx+w*.46,cy,z+h+.12),.17,M('#2c374d'));cyl((cx-w*.45,cy,z+h+.27),(cx+w*.45,cy,z+h+.27),.13,M('#eef4ff'))
    # 처마 밑
    grid(lambda u,v:(cx+(u-.5)*w,cy-d/2+v*d,z-.1+lift*(abs(2*u-1)**4)*(abs(2*v-1)**2)),40,8,M('#5a2f26'))
    n=int(w/.45)
    for i in range(n+1):
        u=i/n;box((cx+(u-.5)*w,cy-d/2+.12,z-.09+lift*(abs(2*u-1)**4)*.8),(.12,.5,.13),M('#8a4a34'))
RED='#8c3a2c';WD='#5b3527';WALL='#c9b79c';LIT='#ffb45a'
def win(cx,y,z,w,h,e=1.25):
    box((cx,y,z),(w,.05,h),M(LIT,e))
    for i in range(6):box((cx-w/2+i*w/5,y-.05,z),(.05,.06,h),M(WD))
    for i in range(5):box((cx,y-.05,z-h/2+i*h/4),(w,.06,.05),M(WD))
    box((cx,y-.05,z-h/2-.05),(w+.2,.12,.12),M(RED));box((cx,y-.05,z+h/2+.05),(w+.2,.12,.12),M(RED))
# 객잔: 앞면 y=0
box((0,3,.2),(12.6,7.4,.7),M('#77808f'));box((0,-.72,.56),(12.8,.24,.05),M('#eef4ff'))
for i in range(3):box((0,-1.0-i*.36,.42-i*.16),(3.2-.0*i,.4,.18),M('#8a93a3'));box((0,-1.05-i*.36,.52-i*.16),(3.2,.3,.05),M('#dfe8f6'))
box((0,3.2,2.0),(11,6,3.0),M(WALL));box((0,3.4,5.0),(8.4,4.8,2.4),M(WALL))
for x in(-5.4,-3.3,-1.35,1.35,3.3,5.4):cyl((x,-.35,.5),(x,-.35,3.55),.15,M(RED));box((x,-.35,.6),(.44,.44,.16),M('#9aa3b2'))
box((0,-.35,3.4),(11.2,.2,.3),M(RED));box((0,.05,3.3),(11.0,.2,.2),M(WD))
for x in(-4.35,-2.3,2.3,4.35):win(x,.17,2.15,1.45,1.35)
roof(0,2.6,3.6,13.6,8.2,1.9,.6);roof(0,3.4,6.35,11.0,6.8,2.2,.7)
for x in(-2.9,-1.0,1.0,2.9):win(x,.97,5.15,1.3,1.1,1.1)
for x in(-4.1,-1.95,0,1.95,4.1):cyl((x,.86,4.4),(x,.86,6.3),.12,M(RED))
for z in(4.62,):box((0,.7,z),(8.6,.08,.1),M(RED))
# 문
box((0,.16,1.75),(2.3,.06,2.5),M('#ffc46b',1.9));box((0,.12,.62),(2.3,.05,.2),M('#8a4a2c',.3))
for x_,w_,h_ in((-.62,.34,.62),(.55,.42,.5),(.05,.3,.36)):box((x_,.11,.52+h_/2+.1),(w_,.03,h_),M('#a85a2e',.35));DR=[]
for sg in(-1,1):
    h=bpy.data.objects.new('hinge',None);sc.collection.objects.link(h);h.location=(sg*1.15,-.02,1.75);DR.append((h,sg))
    box((-sg*.575,0,0),(1.15,.1,2.5),M('#7a3d2b'),par=h);box((-sg*.575,-.07,.35),(.85,.05,1.4),M(LIT,1.1),par=h)
    for i in range(4):box((-sg*(.2+i*.25),-.11,.35),(.05,.04,1.4),M(WD),par=h)
    for i in range(4):box((-sg*.575,-.11,-.3+i*.43),(.85,.04,.05),M(WD),par=h)
# 간판
box((0,-.52,3.05),(2.5,.12,.72),M('#2b1c18'));box((0,-.56,3.05),(2.3,.1,.55),M('#3d2822'))
f=bpy.data.fonts.load('/usr/share/fonts/opentype/noto/NotoSerifCJK-Black.ttc') if os.path.exists('/usr/share/fonts/opentype/noto/NotoSerifCJK-Black.ttc') else bpy.data.fonts.load('/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc')
t=bpy.data.curves.new('t','FONT');t.body='객 잔';t.font=f;t.size=.46;t.align_x='CENTER';t.align_y='CENTER';t.extrude=.02;t.materials.append(M('#f0c86a',.8));o=bpy.data.objects.new('t',t);sc.collection.objects.link(o);o.location=(0,-.63,3.05);o.rotation_euler=(math.pi/2,0,0)
# 등
LN=[]
for x in(-5.0,-1.95,1.95,5.0):
    e=bpy.data.objects.new('lan',None);sc.collection.objects.link(e);e.location=(x,-1.1,3.35);LN.append((e,x))
    cyl((0,0,0),(0,0,-.25),.015,M(WD),par=e);lathe([(.02,-.95),(.12,-.94),(.24,-.82),(.29,-.62),(.24,-.42),(.12,-.3),(.02,-.29)],M('#e2452f',2.4,'#ff6a3a'),24,par=e);box((0,0,-.27),(.24,.24,.06),M('#d9a441'),par=e);box((0,0,-.97),(.22,.22,.06),M('#d9a441'),par=e)
    cyl((0,0,-.98),(0,0,-1.3),.03,M('#d9a441'),par=e)
    l=bpy.data.lights.new('p','POINT');l.energy=95;l.color=(1,.5,.22);l.shadow_soft_size=.3;q=bpy.data.objects.new('p',l);sc.collection.objects.link(q);q.parent=e;q.location=(0,-.3,-.7)
# 땅
def gz(x,y):return .10*math.sin(x*.7+1)*math.sin(y*.5)+.05*math.sin(x*1.9+y*1.3)+max(0,(abs(x)-2.2))*.10*(1 if y<-1.5 else .0)+(-.02 if abs(x)<1.6 else .05)
grid(lambda u,v:((u-.5)*70,-26+v*80,gz((u-.5)*70,-26+v*80) if v<.55 else 0),220,200,M('#dfe9fa'))
# 먼 산
for k,(y,hh,c) in enumerate(((34,13,'#4a5f8c'),(46,22,'#5d74a3'),(60,31,'#7187b4'))):
    xs=np.linspace(-90,90,240);hs=hh*(.45+.3*np.sin(xs*.07+k*2)+.22*np.abs(np.sin(xs*.16+k))+.1*np.abs(np.sin(xs*.43+k)))
    v=[(x,y,-2) for x in xs]+[(x,y,z) for x,z in zip(xs,hs)];n=len(xs);add('m',v,[(i,i+1,n+i+1,n+i) for i in range(n-1)],M(c,.35))
    v=[(x,y-.4,z*.80+.6*math.sin(x*1.3)+.4*math.sin(x*2.9)) for x,z in zip(xs,hs)]+[(x,y-.4,z+.1) for x,z in zip(xs,hs)];add('m',v,[(i,i+1,n+i+1,n+i) for i in range(n-1)],M('#dbe6fb',.45))
v=[(25+3.6*math.cos(a),72,33+3.6*math.sin(a)) for a in np.linspace(0,6.2832,48)[:-1]];add('moon',v,[tuple(range(47))],M('#fff3cf',6))
# 소나무
def pine(x,y,s):
    z0=gz(x,y);cyl((x,y,z0-.2),(x+.1*s,y,z0+2.2*s),.13*s,M('#4a3329'))
    for i in range(5):
        r=(1.55-.27*i)*s;z=z0+(1.1+.72*i)*s;w=lambda a,zz,i=i:.13*math.sin(a*7+i)+.06*math.sin(a*13)
        lathe([(r,z-.25*s),(r*.55,z+.35*s),(.05,z+1.0*s)],M('#2f5a55'),36,w,loc=(x+.03*i,y,0));lathe([(r*.86,z-.06*s),(r*.5,z+.46*s),(.05,z+1.08*s)],M('#eef4ff'),36,lambda a,zz,i=i:.2*math.sin(a*5+i*2)+.09*math.sin(a*11),loc=(x+.03*i,y,0))
for p in((-7.8,-3.2,1.35),(-9.5,1.5,1.8),(8.3,-2.2,1.5),(10.3,2,2.0),(-5.4,-10.6,1.0),(5.6,-12.2,1.15),(-13,5,2.2),(14,6,2.3),(-4.6,-17.6,.9)):pine(*p)
for sg in(-1,1):
    for i in range(9):
        y=-2.8-i*1.5;x=sg*(3.0+.12*math.sin(i));z=gz(x,y);cyl((x,y,z-.2),(x,y,z+.85),.07,M('#5d4033'));lathe([(.1,0),(.09,.08),(.0,.13)],M('#eef4ff'),12,loc=(x,y,z+.83))
        if i<8:
            y2=y-1.5;x2=sg*(3.0+.12*math.sin(i+1));z2=gz(x2,y2)
            for h in(.35,.65):cyl((x,y,z+h),(x2,y2,z2+h),.04,M('#6b4a3a'))
# 나그네
man=bpy.data.objects.new('man',None);sc.collection.objects.link(man);up=bpy.data.objects.new('up',None);sc.collection.objects.link(up);up.parent=man
fold=lambda a,z:(.055*math.sin(a*9)+.04*math.sin(a*5+1))*max(0,1-(z-.3)/1.1)
cloak=lathe([(.40,.26),(.385,.5),(.345,.8),(.30,1.1),(.27,1.32),(.17,1.45),(.09,1.5)],M('#2d3550'),72,fold,par=up);lathe([(.285,1.24),(.29,1.32),(.20,1.45),(.12,1.53)],M('#a63a34'),40,lambda a,z:.05*math.sin(a*6),par=up)
sf_=grid(lambda u,v:(.12+.10*(u-.5)+.10*v*v,.26-.0-.55*v if 0 else -(.24+.12*v+.05*math.sin(v*6)),1.36-.62*v),4,12,M('#a63a34'),par=up)
lathe([(.0,1.60),(.11,1.62),(.12,1.7),(.09,1.8),(0,1.82)],M('#241d1c'),24,par=up)
lathe([(.44,1.60),(.30,1.71),(.15,1.86),(.04,1.97),(0,1.98)],M('#c79a5b'),48,lambda a,z:.012*math.sin(a*24),par=up);lathe([(.33,1.715),(.16,1.885),(.045,1.995),(0,2.0)],M('#eef4ff'),40,lambda a,z:.12*math.sin(a*4)+.05*math.sin(a*9),par=up)
cyl((.34,-.30,1.42),(-.30,-.36,.62),.035,M('#1d1a22'),par=up);cyl((.34,-.30,1.42),(.47,-.288,1.58),.028,M('#d9a441'),par=up);cyl((.32,-.30,1.40),(.36,-.299,1.445),.055,M('#d9a441'),par=up)
LG=[]
for sg in(-1,1):
    e=bpy.data.objects.new('leg',None);sc.collection.objects.link(e);e.parent=man;e.location=(sg*.12,0,.7);LG.append((e,sg));cyl((0,0,0),(0,0,-.62),.07,M('#3a3440'),par=e);box((0,.05,-.64),(.13,.27,.11),M('#241d1c'),par=e)
Y0,V=-14.6,1.22;STEP=.61
def my(t):
    q=min(t,9.4);y=Y0+V*q;return y
FP=[]
for i in range(40):
    y=-15.6+i*STEP*.98
    if y>-2.2:break
    sg=1 if i%2 else -1;x=.13*sg;o=add('fp',[(.075*math.cos(a),.15*math.sin(a),0) for a in np.linspace(0,6.2832,16)[:-1]],[tuple(range(15))],M('#8fa6d0'),(x,y,gz(x,y)+.012));FP.append((o,y))
# 빛
s=bpy.data.lights.new('s','SUN');s.energy=1.5;s.color=(.62,.75,1);s.angle=.03;o=bpy.data.objects.new('s',s);sc.collection.objects.link(o);o.rotation_euler=(math.radians(48),0,math.radians(-38))
l=bpy.data.lights.new('d','AREA');l.shape='RECTANGLE';l.size=2.0;l.size_y=2.3;l.color=(1,.66,.32);dl=bpy.data.objects.new('d',l);sc.collection.objects.link(dl);dl.location=(0,-.15,1.7);dl.rotation_euler=(math.radians(-90+20)*-1,0,0);dl.rotation_euler=(math.radians(-80),0,math.pi) if 0 else Vector((0,-1,-.25)).to_track_quat('-Z','Y').to_euler()
sc.world=bpy.data.worlds.new('w');sc.world.use_nodes=True;b=sc.world.node_tree.nodes['Background'];b.inputs[0].default_value=(*lin('#4d68a8'),1);b.inputs[1].default_value=.55
cam=bpy.data.cameras.new('c');co=bpy.data.objects.new('c',cam);sc.collection.objects.link(co);sc.camera=co;cam.lens=30;cam.clip_end=300
ez=lambda t:(lambda q:q*q*(3-2*q))(max(0,min(1,t)))
sc.render.engine='CYCLES';sc.cycles.samples=S;sc.cycles.use_denoising=True;sc.cycles.max_bounces=3;sc.cycles.diffuse_bounces=2;sc.render.use_persistent_data=True
sc.render.resolution_x=W;sc.render.resolution_y=H;sc.view_settings.view_transform='Standard'
vl=sc.view_layers[0];vl.use_pass_z=True;vl.use_pass_normal=True
im=sc.render.image_settings
try:im.media_type='MULTI_LAYER_IMAGE'
except Exception:pass
im.file_format='OPEN_EXR_MULTILAYER';im.color_depth='16'
for n in FR:
    t=n/FPS;y=my(t);z=gz(0,y);ph=t*V/STEP*math.pi;st=1
    if y>-2.0:z=max(z,min(.55,(y+2.0)*.42))
    man.location=(.0,y,z+.025*abs(math.sin(ph)));up.rotation_euler=(-.05,.03*math.sin(ph),.05*math.sin(ph))
    for e,sg in LG:e.rotation_euler[0]=.48*sg*math.sin(ph)
    for e,x in LN:e.rotation_euler=(.10*math.sin(t*2.1+x),.13*math.sin(t*1.7+x*2),0)
    k=ez((t-7.5)/1.6)
    for h,sg in DR:h.rotation_euler[2]=sg*1.45*k*(1)
    l.energy=1+260*k
    for o,fy in FP:o.hide_render=fy>y-.12
    c=ez(t/10);co.location=(1.55-1.25*c,-19.2+6.6*c,1.25+1.35*c);look=Vector((0,-3+3*c,2.75-.45*c));co.rotation_euler=(look-co.location).to_track_quat('-Z','Y').to_euler();cam.lens=27+7*c
    sc.render.filepath=f'{OUT}/{n:04d}.exr';bpy.ops.render.render(write_still=True)
