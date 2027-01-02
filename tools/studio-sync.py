# 델로앱 '영상' 화면 자료 만들기. 비공개 저장소(toon 가지)를 읽어 목록·대본·장면을 만들고, 영상은 가볍게 줄여
# 로그인해야 열리는 저장 공간(워커 delo-studio)에 올린다. ★ 이 저장소와 실행 기록은 공개라 제목·대본·주소를 절대 출력하지 않는다(개수만).
import ast,glob,hashlib,json,os,re,subprocess,sys,time,urllib.request,datetime as D
SRC=os.environ.get('SRC','_src');MAIN=os.environ.get('MAINSRC','_main');BASE=os.environ.get('STUDIO','https://delo-studio.deloshopdelo.workers.dev')
R='dldnjsdn0102-commits/nb08-pipeline';DRY=os.environ.get('DRY');T0=time.time();LIMIT=int(os.environ.get('LIMIT_SEC','2700'))
KST=D.timezone(D.timedelta(hours=9));NOW=D.datetime.now(KST)
def rd(p):
    try:return open(os.path.join(SRC,p),encoding='utf8').read()
    except Exception:return ''
def js(p,d=None):
    try:return json.loads(rd(p))
    except Exception:return d
def gh(path,raw=False):
    q=urllib.request.Request('https://api.github.com/'+path,headers={'authorization':'Bearer '+os.environ['GH_TOKEN'],'accept':'application/vnd.github.raw' if raw else 'application/vnd.github+json','user-agent':'studio'})
    return urllib.request.urlopen(q,timeout=180)
_t={}
def tree(b):
    if b not in _t:
        try:_t[b]={x['path']:x['sha'] for x in json.load(gh(f'repos/{R}/git/trees/{b}?recursive=1'))['tree'] if x['type']=='blob'}
        except Exception:_t[b]={}
    return _t[b]
_o=[0,'']
def oidc():
    if time.time()-_o[0]>200:
        q=urllib.request.Request(os.environ['ACTIONS_ID_TOKEN_REQUEST_URL']+'&audience=delo-studio',headers={'authorization':'Bearer '+os.environ['ACTIONS_ID_TOKEN_REQUEST_TOKEN']})
        _o[1]=json.load(urllib.request.urlopen(q))['value'];_o[0]=time.time()
    return _o[1]
def api(m,p,data=None,ct='application/octet-stream'):
    if DRY:
        if m=='PUT':
            f='dry/'+p.split('/in/')[1];os.makedirs(os.path.dirname(f),exist_ok=True);open(f,'wb').write(data)
        return b'[]'
    for k in range(4):
        try:return urllib.request.urlopen(urllib.request.Request(BASE+p,data=data,method=m,headers={'authorization':'Bearer '+oidc(),'content-type':ct,'user-agent':'studio'}),timeout=300).read()
        except Exception as e:
            if k==3:raise RuntimeError(f'{m} 실패 {getattr(e,"code","")}')
            time.sleep(4)
# ---------- 대본·장면 ----------
NM={'dc':dict(A='당대표',B='맹보좌관',X='예스맨들',Y='예스맨',D='무조건반대당 대표',C='청년',P='편의점 직원',M='면접관',F='허풍만',L='공무원',Q='뉴스',G='위원장',H='대법원장',I='조리사',J='의사',K='대학생',N='기장',U='판사',W='선배 판사',R='세입자',V='집주인',O='할머니'),
    'nc':dict(S='나',B='부장',J='수민',G='이 과장',L='과장님',C='마트 담당',I='인사 담당',M='민재',H='본부장'),'delo':dict(H='남편',W='아내',S='설명')}
def names(ch,d):
    n=dict(NM[ch])
    for f in('scenes.txt','sets.txt'):
        for k,v in re.findall(r'NAME\.([A-Za-z])\s*=\s*\["([^"]+)"',rd(f'{d}/{f}')):n[k]=v
    return n
def parse_script(t,n):
    out=[];cur=None
    for l in t.split('\n'):
        l=l.rstrip()
        m=re.match(r'#(\d+)\s*(.*)',l)
        if m:cur=dict(n=int(m[1]),title=re.sub(r"\s*타이틀\s*'.*?'",'',m[2]).strip(),lines=[]);out.append(cur);continue
        p=l.split('|')
        if len(p)>=3 and re.fullmatch(r'\w{1,5}',p[0]) and cur is None:cur=dict(n=1,title='',lines=[]);out.append(cur)
        if len(p)>=3 and re.fullmatch(r'\w{1,5}',p[0]):cur['lines'].append([n.get(p[1],p[1]),(p[3] if len(p)>3 and p[3].strip() else p[2]).strip()])
    return [s for s in out if s['lines'] and s['n']!=99]
def parse_lines_py(t,n):
    out=[]
    for m in re.finditer(r'^S\[(\d+)\]\s*=\s*(\[.*?\])\s*$(?=\n(?:S\[|\Z|[A-Za-z#\n]))',t,re.S|re.M):
        try:L=ast.literal_eval(m[2])
        except Exception:continue
        out.append(dict(n=int(m[1]),title='',lines=[[n.get(x[1],x[1]),(x[3] if len(x)>3 and isinstance(x[3],str) and x[3] else x[2])] for x in L]))
    return out
def parse_md(t):
    out=[];cur=None;who=''
    for l in t.split('\n'):
        l=l.strip();m=re.match(r'##\s*(\d+)\.\s*(.*)',l)
        if m:cur=dict(n=int(m[1]),title=m[2],lines=[]);out.append(cur);continue
        if re.match(r'#',l):cur=None;continue
        if not cur or not l or l=='---':continue
        m=re.match(r'^\*{0,2}(\([^)]{1,8}\)|[^:：]{1,14})\*{0,2}\s*[:：]\s*(.+)$',l)
        if l.startswith('(속마음)'):cur['lines'].append(['속마음',l[5:].strip()])
        elif m:cur['lines'].append([m[1].strip('()'),m[2]])
        else:cur['lines'].append(['',l])
    return [s for s in out if s['lines']]
def order(s,d):
    o=[int(x) for x in re.findall(r'\d+',rd(f'{d}/order.txt'))]
    if o and set(o)=={x['n'] for x in s}:return sorted(s,key=lambda x:o.index(x['n']))
    return s
def script(ch,ep):
    d=f'delo/ep{ep}' if ch=='delo' and rd(f'delo/ep{ep}/script.txt') else f'ep{ep}'
    n=names(ch,d);t=rd(f'{d}/script.txt');s=[];src=''
    if ch=='nc' and rd(f'{d}/daebon.md'):s=parse_md(rd(f'{d}/daebon.md'));src='확정 대본'
    if not s and t:s=order(parse_script(t,n),d);src='확정 대본'
    if not s and rd(f'{d}/lines.py'):s=order(parse_lines_py(rd(f'{d}/lines.py'),n),d);src='확정 대본'
    if not s:s=parse_script(rd(f'pipe/{ch}/full-{ep}.txt'),n);src='쓰는 중인 대본'
    if not s:
        x=rd(f'pipe/{ch}/{ep}-draft.md');i=re.search(r'^# 대본',x,re.M);s=parse_md(x[i.start():] if i else x);src='쓰는 중인 대본'
        if not s and x:return [],'초안 메모',d,x[:30000]
    return s,src if s else '',d,''
# ---------- 예약·주소 ----------
def when(m,d,t):
    y=NOW.year+(1 if int(m)<NOW.month-6 else -1 if int(m)>NOW.month+6 else 0);return f'{y}-{int(m):02d}-{int(d):02d} {t}'
def from_log(q):
    for l in reversed(q.get('log',[])):
        if '예약됨' not in l[:30] and 'youtu' not in l and '본편' not in l:continue
        b=l[17:];ids=[x for x in re.findall(r'(?<![\w-])([\w-]{11})(?![\w-])',b) if re.search(r'[A-Z]',x) and re.search(r'[a-z0-9_-]',x)]
        if not ids:continue
        ts=[];last=None
        for m in re.finditer(r'(?:(\d{1,2})/(\d{1,2}) )?(\d\d:\d\d)',re.split(r'인스타',b)[0]):
            if m[1]:last=(m[1],m[2])
            if last:ts.append(when(*last,m[3]))
        ts=ts[:len(ids)]+['']*(len(ids)-len(ts));return list(zip(ids,ts))
    return []
def cell(t):return re.sub(r'\s*←.*','',t).strip()
def upload(d):
    t=rd(f'{d}/UPLOAD.txt') or rd(f'{d}/SHORTS-UPLOAD.txt');o=dict(title='',desc='',shorts={},text=t[:9000])
    m=re.search(r'^제목:\s*(.+)$',t,re.M);o['title']=m[1].strip() if m else ''
    m=re.search(r'^설명란:\s*\n([\s\S]+?)(?=\n\s*\n?\[쇼츠\]|\Z)',t,re.M);o['desc']=m[1].strip()[:3000] if m else ''
    m=re.search(r'표지:\s*\S*?-(\d)\.jpg',t);o['cover']=int(m[1]) if m else 1
    for m in re.finditer(r'^(?:short-)?(\d)(?:\.mp4|번)\s*\|\s*([^|]+)\|\s*(.+)$',t,re.M):o['shorts'][int(m[1])]=(m[2].strip(),cell(m[3]))
    return o
ST={'초안':'대본 쓰는 중','각색중':'대본 다듬는 중','대본확정':'제작 차례 기다림','제작중':'영상 만드는 중','완성':'검수 차례 기다림','검수중':'검수하는 중','검수끝':'예약 걸 차례','예약됨':'공개 예약됨','공개됨':'공개됨','수정요청':'고칠 차례','보류':'보류'}
STEP={'초안':1,'각색중':1,'대본확정':2,'제작중':3,'수정요청':3,'완성':4,'검수중':4,'검수끝':4,'예약됨':5,'공개됨':6,'보류':0}
jobs=[]   # (올릴 이름, 가지 또는 @main, 파일, 종류)
def med(ch,ep,name,br,path,kind):
    sha=tree(br).get(path)
    if not sha:return ''
    k=f'm/{ch}/{ep}/{name}-{sha[:8]}.'+('webp' if kind[0]=='i' else 'mp4');jobs.append((k,sha,kind,ep));return k
def build():
    Y=js('pipe/yt.json',{}) or {};game=js('pipe/game-open.json',{}) or {};idx={'at':NOW.strftime('%Y-%m-%d %H:%M'),'ch':{'nc':[],'dc':[],'delo':[]}};det={}
    eps=[(c,json.load(open(f,encoding='utf8'))) for c in('nc','dc','delo') for f in glob.glob(f'{SRC}/pipe/{c}/[0-9]*.json')]
    have={(c,q['ep']) for c,q in eps}
    for k,v in Y.get('ep',{}).items():
        c,e=re.match(r'([a-z]+)(\d+)',k).groups()
        if (c,int(e)) not in have:eps.append((c,dict(ep=int(e),title=v.get('title',''),plot='',log=[],state='예약됨',at='')))
    for c,q in eps:
        e=q['ep'];o=Y.get('ep',{}).get(f'{c}{e}',{});sc,src,d,memo=script(c,e);u=upload(d);br=f'toon-{c}-ep{e}';t=tree(br)
        if o.get('video'):br,vp=o['video'].split(':')
        else:vp=next((p for p in(f'ep{e}.mp4',f'delo-ep{e}.mp4') if p in t),f'ep{e}.mp4')
        t=tree(br);tall=vp.startswith('delo-');lk=from_log(q);y=o.get('yt') or (lk[0][0] if lk else '');at=o.get('at') or (lk[0][1] if lk else '')
        st=q['state'];
        if y and at and at<=NOW.strftime('%Y-%m-%d %H:%M'):st='공개됨'
        cov=[]
        for p in sorted(t):
            m=re.fullmatch(r'(?:cover|thumb)[-_]?(\d)\.jpg|표지(\d)\.jpg',p)
            if m:cov.append([int(m[1] or m[2]),med(c,e,f'c{m[1] or m[2]}',br,p,'i640')])
            elif re.fullmatch(r'delo-ep\d+-cover\.jpg',p):cov.append([1,med(c,e,'c1',br,p,'i480')])
        if o.get('cover'):a,b_=o['cover'].split(':');cov.append([u['cover'],med(c,e,'c1',a,b_,'i640')])
        cov.sort(key=lambda x:x[0]!=u['cover'])
        bd={}
        for p in t:
            m=re.fullmatch(r'su(?:\d+_|_e)(\d+)\.jpg',p)
            if m:bd[int(m[1])]=med(c,e,f'b{m[1]}',br,p,'i900')
        still=next((med(c,e,'b0',br,p,'i1000') for p in t if p.endswith('-stills.jpg')),'')
        for s in sc:s['img']=bd.get(s['n'],'')
        sh=[];sb=f'toon-{c}-ep{e}';stree=tree(sb)
        ns=sorted({x['n'] for x in o.get('shorts',[])}|set(u['shorts'])|{int(m[1]) for p in stree for m in [re.fullmatch(r'short-(\d)\.mp4',p)] if m})
        for n in ns:
            z=next((x for x in o.get('shorts',[]) if x['n']==n),{});f=z.get('file') or f'{sb}:short-{n}.mp4';b2,p2=f.split(':')
            L=u['shorts'].get(n,('',''));ly=[x for x in lk[1:]] if not o else []
            zi,zt=(z.get('yt',''),z.get('at',''))
            if not zi and L[0] and ly:
                m=re.match(r'(\d+)/(\d+)\S*\s+(\d\d:\d\d)',L[0])
                if m:
                    w=when(m[1],m[2],m[3]);hit=next((x for x in ly if x[1]==w),None)
                    if hit:zi,zt=hit
            sh.append(dict(n=n,title=z.get('title') or L[1],yt=zi,at=zt,note='' if zi else (L[0] if '여분' in L[0] else ''),v=med(c,e,f's{n}',b2,p2,'v540')))
        v=med(c,e,'v',br,vp,'v400' if tall else 'v960')
        g=''
        if c=='nc' and (str(e) in game or f'toon-nc-game{e}' in BR):g=game.get(str(e),'')[:16].replace('T',' ') or '만들어 둠, 여는 날 아직'
        T_=o.get('title') or (u['title'] if u['title'] else q['title']);T_=re.sub(r'\s*\|\s*대충민국 \d+화$','',T_);kind='쇼츠' if tall or '[쇼츠]' in q['title'] else '본편';T_=re.sub(r'^\[(쇼츠|롱폼)\]\s*','',T_)
        it=dict(e=e,t=T_,k=kind,s=st,l=ST.get(st,st),p=STEP.get(st,1),at=q['at'],w=at,yt=y,c=cov[0][1] if cov else '',v=bool(v),sh=[[x['yt'],x['at'],x['title']] for x in sh],g=g,nc=len(sc),ni=sum(1 for s in sc if s['img']))
        idx['ch'][c].append(it)
        det[f'{c}/{e}']=dict(ch=c,**it,plot=q.get('plot',''),src=src,memo=memo,sc=sc,still=still,covers=[x[1] for x in cov],video=v,shorts=sh,desc=u['desc'],up=u['text'],log=q.get('log',[])[-14:][::-1],game=g,tall=tall)
    for c in idx['ch']:idx['ch'][c].sort(key=lambda x:-x['e'])
    # 방들이 방금 한 일: 상태 기록(편·상태마다 가장 새것 하나)과 작가방·게임방이 저장한 기록
    lim=(NOW-D.timedelta(hours=48)).strftime('%Y-%m-%d %H:%M');fd={}
    for c,q in eps:
        for l in q.get('log',[]):
            m=re.match(r'(\d{4}-\d\d-\d\d \d\d:\d\d) (\S+)',l)
            if m and m[1]>=lim and m[2] in ST:fd[(c,q['ep'],m[2])]=m[1]
    feed=[[t,c,str(e),s,''] for (c,e,s),t in fd.items()];cnt={}
    try:cm=json.load(gh(f'repos/{R}/commits?sha=toon&per_page=100'))
    except Exception:cm=[]
    for x in cm:
        msg=x['commit']['message'].split('\n')[0];t=D.datetime.fromisoformat(x['commit']['author']['date'].replace('Z','+00:00')).astimezone(KST).strftime('%Y-%m-%d %H:%M')
        m=re.match(r'(series1|series-school|series-wuxia|series-noir|series-gamble|series-family|series-thriller)\s*:\s*(.+)',msg) or re.match(r'(game) (\d+)\s*:\s*(.+)',msg)
        if not m or t<lim or re.match(r'기록( |$)',m[2]):continue
        k=m[1] if m[1]!='game' else 'game'+m[2];cnt[k]=cnt.get(k,0)+1
        if cnt[k]<=2:feed.append([t,m[1],'' if m[1]!='game' else m[2],'','' if m[1]=='game' and m[3] in ST else m[2 if m[1]!='game' else 3][:80]] if m[1]!='game' or m[3] not in ST else [t,'game',m[2],m[3],''])
    idx['feed']=sorted(feed,reverse=True)[:60]
    # 웹툰 작가방
    ser=[]
    for key,nm in(('series1','직장'),('series-school','학원물'),('series-wuxia','무협'),('series-noir','느와르'),('series-gamble','도박판'),('series-family','가족 복수극'),('series-thriller','공포')):
        b=f'pipe/nc/{key}';plot=rd(f'{b}/줄거리.md');rec=rd(f'{b}/기록.md')
        if not plot:continue
        if key not in('series1','series-school','series-wuxia'):
            if '대표에게 보여 줄 것:' not in '\n'.join(l for l in rec.split('\n')[:40] if '아직' not in l and '바꾼다' not in l):nm+='(검사 중)'
            for q,h in(('인물','인물'),('게임','게임 방식')):
                z=rd(f'{b}/{q}.md')
                if z:plot+='\n\n---\n# '+h+'\n'+z
        ch=[]
        for f in sorted(glob.glob(f'{SRC}/{b}/대본-*.md')+glob.glob(f'{SRC}/{b}/번외대본-*.md')):
            x=open(f,encoding='utf8').read();s=parse_md(x);n=int(re.search(r'(\d+)\.md$',f)[1]);ex='번외' in f
            det[f'{key}/{"x" if ex else ""}{n}']=dict(ch=key,e=n,t=re.sub(r'^#+\s*','',x.split('\n')[0]),sc=s,memo='' if s else x[:40000],src='쓰는 중인 대본')
            ch.append(dict(n=n,x=ex,t=re.sub(r'^#+\s*','',x.split('\n')[0]),len=len(re.sub(r'\s','',x))))
        det[f'{key}/plot']=dict(ch=key,e=0,t=nm+' 웹툰 전체 줄거리',memo=plot[:60000],sc=[]);det[f'{key}/rec']=dict(ch=key,e=0,t=nm+' 작업 기록',memo=rec[:20000],sc=[])
        ser.append(dict(k=key,t=nm,name=re.sub(r'^#+\s*','',plot.split('\n')[0])[:80],ch=ch))
    idx['series']=ser
    # 델로 인스타방 짧은 영상
    cl=[]
    for x in Y.get('clips',[]):
        s=x['file'].split('/')[-1];cl.append(dict(id=s,d=x['d'],t=x['title'],yt=x['yt'],c=med('delo',s,'c','main:art/ig/review',s+'-cover.jpg','i480'),v=med('delo',s,'v','main:art/ig/review',s+'.mp4','v540')))
    idx['clips']=cl[::-1];idx['old']={c:[dict(yt=r[0],d=r[1],vis=r[2],t=r[3],v=(med(c,'old',r[4].split('-')[-1]+'v',r[4].split(':')[0],r[4].split(':')[1]+'.mp4','v540') if len(r)>4 and r[4] else ''),c=(med(c,'old',r[4].split('-')[-1]+'c',r[4].split(':')[0],r[4].split(':')[1]+'.jpg','i480') if len(r)>4 and r[4] else '')) for r in L] for c,L in Y.get('old',{}).items()}
    return idx,det
def make(sha,kind,ext):
    s=f'tmp/{sha[:12]}'+('.jpg' if ext=='webp' else '');o=s+'.'+ext;w=int(kind[1:])
    with open(s,'wb') as f,gh(f'repos/{R}/git/blobs/{sha}',True) as r:
        while True:
            b=r.read(1<<20)
            if not b:break
            f.write(b)
    if ext=='webp':a=['-vf',f"scale='min({w},iw)':-2",'-quality','74']
    else:
        r={960:'520k',540:'800k',400:'600k'}[w];a=['-vf',f"scale='min({w},iw)':-2",'-c:v','libx264','-preset','fast','-crf','26','-maxrate',r,'-bufsize','2M','-g','75','-pix_fmt','yuv420p','-c:a','aac','-b:a','80k','-movflags','+faststart']
    subprocess.run(['ffmpeg','-v','quiet','-y','-i',s,*a,o],check=True);d=open(o,'rb').read();os.remove(s);os.remove(o);return d
def main():
    global BR
    BR=set()
    for i in range(1,5):
        x=json.load(gh(f'repos/{R}/branches?per_page=100&page={i}'));BR|={b['name'] for b in x}
        if len(x)<100:break
    _t['main:art/ig/review']=tree('main:art/ig/review') if 0 else None
    try:_t['main:art/ig/review']={x['path']:x['sha'] for x in json.load(gh(f'repos/{R}/git/trees/main:art/ig/review'))['tree']}
    except Exception:_t['main:art/ig/review']={}
    class M(dict):pass
    real=tree
    globals()['tree']=lambda b:real(b) if b in BR or b in _t else {}
    idx,det=build();have=set(json.loads(api('GET','/in/list') or b'[]'))
    def ready(o):return json.dumps(o,ensure_ascii=False).encode()
    def put_index():idx['have']=len([1 for j in jobs if j[0] in have]);idx['need']=len(jobs);api('PUT','/in/index.json',ready(idx),'application/json')
    old=js_remote()
    n=0
    for k,v in det.items():
        b=ready(v);h=hashlib.sha256(b).hexdigest()[:16]
        if old.get(k)!=h:api('PUT',f'/in/ep/{k}.json',b,'application/json');n+=1
        old[k]=h
    api('PUT','/in/hash.json',ready({k:old[k] for k in det}),'application/json');put_index()
    os.makedirs('tmp',exist_ok=True)
    todo=sorted([j for j in jobs if j[0] not in have],key=lambda j:(j[2][0]!='i',j[0].split('/')[-1][0]!='s' and 0,-(j[3] if isinstance(j[3],int) else 0)));bad=0;ok=0
    if DRY:print('DRY',len(det),'편',len(jobs),'파일');return
    for k,sha,kind,_ in todo:
        if time.time()-T0>LIMIT:break
        try:api('PUT','/in/'+k,make(sha,kind,k.split('.')[-1]),'image/webp' if k.endswith('webp') else 'video/mp4');have.add(k);ok+=1;(ok%30==0) and put_index()
        except Exception as e:bad+=1;print('못 넣음',k,type(e).__name__,str(e)[:30] if isinstance(e,RuntimeError) else '')
    put_index();live={j[0] for j in jobs};gone=[k for k in have if k.startswith('m/') and k not in live]
    if gone and len(gone)<60 and len(live)>200:api('POST','/in/delete',json.dumps(gone).encode(),'application/json')
    print('편',len(det),'바뀐 글',n,'새 파일',ok,'실패',bad,'남음',len(todo)-ok-bad,'지움',len(gone))
def js_remote():
    if DRY:return {}
    try:return json.loads(api('GET','/in/get/hash.json'))
    except Exception:return {}
if __name__=='__main__':
    try:main()
    except Exception as e:   # 공개 기록에 내용이 새지 않게 종류와 줄 번호만
        if DRY:raise
        import traceback
        print('실패',type(e).__name__,[f.lineno for f in traceback.extract_tb(e.__traceback__)],str(e)[:40] if isinstance(e,RuntimeError) else '');sys.exit(1)
