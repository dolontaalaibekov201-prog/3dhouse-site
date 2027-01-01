# usage: python3 -I crm_sync.py <crm_products_dir> <page_in.html> <page_out.html>
import json,glob,sys,re,datetime
crm_dir,src,dst=sys.argv[1:4]
H='mvr01lyl1swcz'
P={}
for f in glob.glob(crm_dir+'/*.json'):
    x=json.load(open(f,encoding='utf-8')); d=x.get('data',x)
    if d.get('companyId')==H: P[f.split('/')[-1][:-5]]=d
s=open(src,encoding='utf-8').read()
m=re.findall(r'/\*CRM-MAP-START\*/\s*const CRM_MAP = (\{.*?\});\s*/\*CRM-MAP-END\*/',s,flags=re.S)
assert len(m)==1,'CRM_MAP block not found'
MAP=json.loads(m[0])
# ---------- авто-добавление: всё, что есть в CRM с ценой и ещё не привязано, получает карточку ----------
import html as _h
MINP=50   # цена ниже — похоже на ошибку в CRM, на сайт не ставим
TR=dict(zip('абвгдеёжзийклмнопрстуфхцчшщъыьэюя',['a','b','v','g','d','e','e','zh','z','i','j','k','l','m','n','o','p','r','s','t','u','f','h','c','ch','sh','sch','','y','','e','yu','ya']))
def slugify(n):
    x=''.join(TR.get(ch,ch) for ch in n.lower().replace('×','x'))
    return re.sub(r'[^a-z0-9]+','-',x).strip('-')[:48].strip('-') or 'tovar'
def sect(d):
    n=(d.get('name') or '').lower()
    if d.get('category')=='Принтеры': return 'printers','printers','3D-принтер'
    if n.startswith(('хотэнд','сопло','сопла')): return 'parts','nozzles',''
    if 'пластина' in n or n.startswith(('стол ','рабочий стол')): return 'plates','plates',''
    return 'ams','ams',''
def label(n):
    n=re.sub(r'^(Bambu Lab|Snapmaker|FlashForge)\s+','',n); out=''
    for w in n.split():
        if out and len(out)+1+len(w)>14: break
        out=(out+' '+w).strip()
    return out[:16].rstrip(' ,—-')
def card(pid,cat,name,d,vis):
    e=_h.escape
    return ('\n<article class="card" data-pid="%s" data-cat="%s" data-name="%s">\n <div class="vis">%s</div>\n <div class="cb">\n  <h3>%s</h3>\n  <p class="d">%s</p>\n  <div class="foot">\n   <div class="pr"><b>0</b><span>сом</span></div>\n   <div class="act" data-id="%s" data-n="%s" data-p="0"></div>\n  </div>\n </div>\n</article>'
            % (pid,cat,e((name+' '+d).strip().lower(),True),vis,e(name),e(d),pid,e(name,True)))
docs_used={r['doc'] for r in MAP.values() if 'doc' in r}; cats_used={r['cat'] for r in MAP.values() if 'cat' in r}
taken=set(MAP)|set(re.findall(r'data-pid="([^"]+)"',s))|{r.get('slug') for r in MAP.values()}
added=[];skipped=[];new={}
for i,d in sorted(P.items(),key=lambda t:(t[1].get('name') or '',t[0])):
    pr=d.get('price') or 0; c=d.get('category') or ''; nm=(d.get('name') or '').strip()
    if not pr>0 or not nm or i in docs_used or c in cats_used: continue
    if pr<MINP: skipped.append('%s (%s сом)'%(nm,int(pr))); continue
    if c.startswith('Филамент / '):
        ser=c.split(' / ',1)[1].strip(); key=('cat',c)
        if key in new: continue
        base=slugify(ser); ent={'cat':c,'dd':'','n':ser}; sec,dc,dd=('filament','filament','Пластик для 3D-печати'); nm=ser
        vis='<div class="ph spool"><span style="--c:#c9c6bf"></span></div>'
    else:
        key=('doc',i); base=slugify(nm); ent={'doc':i}; sec,dc,dd=sect(d)
        vis='<div class="ph model"><span>%s</span></div>'%_h.escape(label(nm))
    pid=base;k=2
    while pid in taken or not re.match(r'[a-z]',pid): pid=('t-'+base) if not re.match(r'[a-z]',base) and k==2 else '%s-%d'%(base,k); k+=1
    taken.add(pid); ent['slug']=pid; ent['auto']=1; new[key]=pid
    a=s.find('<section id="%s" class="cat">'%sec); assert a>=0,'section '+sec
    b=s.find('</section>',a); j=s.rfind('</article>',a,b); assert j>a,'grid '+sec
    j+=len('</article>'); s=s[:j]+card(pid,dc,nm,dd,vis)+s[j:]
    MAP[pid]=ent; added.append('%s | %s'%(pid,nm))
# счётчик в заголовке раздела («4 вида») — по числу карточек
FORMS={'вид':('вид','вида','видов'),'позиц':('позиция','позиции','позиций'),'модел':('модель','модели','моделей'),'товар':('товар','товара','товаров'),'цвет':('цвет','цвета','цветов'),'материал':('материал','материала','материалов')}
def _pl(n,f):
    a,b=n%10,n%100
    return f[0] if a==1 and b!=11 else (f[1] if 2<=a<=4 and not 12<=b<=14 else f[2])
def _cnum(m_):
    sec=s[m_.start():s.find('</section>',m_.start())]; n=sec.count('<article class="card')
    def rep(t):
        w=t.group(2); f=next((v for k,v in FORMS.items() if w.startswith(k)),None)
        return t.group(1)+str(n)+' '+(_pl(n,f) if f else w)+t.group(3)
    return re.sub(r'(<span class="cnum">)\d+ ([а-яё]+)(</span>)',rep,m_.group(0),count=1)
s=re.sub(r'<section id="[^"]+" class="cat">.*?</div>',_cnum,s,flags=re.S)
if added:
    s,k=re.subn(r'(/\*CRM-MAP-START\*/\s*const CRM_MAP = )\{.*?\}(;\s*/\*CRM-MAP-END\*/)',lambda m_:m_.group(1)+json.dumps(MAP,ensure_ascii=False)+m_.group(2),s,flags=re.S); assert k==1
def plural(n):
    a,b=n%10,n%100
    return 'цвет' if a==1 and b!=11 else ('цвета' if 2<=a<=4 and not 12<=b<=14 else 'цветов')
out={};miss=[]
for pid,r in MAP.items():
    e={}
    if 'doc' in r:
        d=P.get(r['doc'])
        if not d or not (d.get('price') or 0)>0: miss.append(pid); continue
        e={'p':int(d['price']),'q':max(0,int(d.get('stock') or 0))}
        if r.get('d'): e['d']=r['d']
    else:
        v=[dict(d,_id=i) for i,d in P.items() if d.get('category')==r['cat'] and (d.get('price') or 0)>0]
        big=[d for d in v if d['price']>=500]
        g=big or v
        if not g: miss.append(pid); continue
        w=re.search(r'(\d+(?:[.,]\d+)?\s?(?:кг|г))\b',g[0].get('name') or '')
        cols=[]
        for d in sorted(g,key=lambda d:(-(d.get('stock') or 0),d['_id'])):
            if (d.get('stock') or 0)>0:
                c=re.search(r'\(([^()]*(?:\([^()]*\))?[^()]*)\)\s*$',d.get('name') or '')
                c=(c.group(1) if c else d.get('name') or '').strip()
                if c and c not in cols: cols.append(c)
        e={'p':int(min(d['price'] for d in g)),'q':int(sum(max(0,d.get('stock') or 0) for d in g)),'cl':', '.join(cols)}
        parts=[r.get('dd') or '']+([w.group(1)] if w else [])+([str(len(cols))+' '+plural(len(cols))] if cols else [])
        e['d']=' · '.join(x for x in parts if x)
        ser=r['cat'].split(' / ',1)[-1]; vv=[]
        for d in sorted(v,key=lambda d:(-(d['price']>=500),-(d.get('stock') or 0),d['_id'])):
            n=d.get('name') or ''
            ww=re.search(r'(\d+(?:[.,]\d+)?\s?(?:кг|г))\b',n)
            cc=re.search(r'\(([^()]*(?:\([^()]*\))?[^()]*)\)\s*$',n)
            en=n[len(ser):] if n.startswith(ser) else n
            if ww and ww.group(1) in en: en=en[:en.find(ww.group(1))]
            en=en.strip()
            vv.append([d['_id'],(cc.group(1).strip() if cc else en),en,int(d['price']),max(0,int(d.get('stock') or 0)),ww.group(1) if ww else ''])
        e['v']=vv
    if r.get('n'): e['n']=r['n']
    out[pid]=e
old=re.findall(r'/\*CRM-SYNC-START\*/\s*const CRM = (\{.*?\});\s*const CRM_AT',s,flags=re.S)
assert len(old)==1,'CRM block not found'
oldc=json.loads(old[0])
at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=6))).strftime('%d.%m.%Y %H:%M')
block='/*CRM-SYNC-START*/\nconst CRM = '+json.dumps(out,ensure_ascii=False)+';\nconst CRM_AT = "'+at+'";\n/*CRM-SYNC-END*/'
s,k=re.subn(r'/\*CRM-SYNC-START\*/.*?/\*CRM-SYNC-END\*/',lambda _:block,s,flags=re.S); assert k==1
open(dst,'w',encoding='utf-8').write(s)
print('CHANGED' if out!=oldc else 'SAME')
for pid in sorted(set(out)|set(oldc)):
    a,b=oldc.get(pid),out.get(pid)
    if a!=b: print(pid,'|',(a or {}).get('p'),(a or {}).get('q'),'->',(b or {}).get('p'),(b or {}).get('q'))
print('MISSING',miss)
print('ADDED',len(added))
for a in added: print('  +',a)
print('SKIPPED_PRICE',skipped)
