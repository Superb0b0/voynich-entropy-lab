"""Post-cutoff training-only geometry replay; no scientific endpoint.
Run in restricted workspace with previously produced reference manifests and key.
Never print or export IDs, tokens, or detailed manifests.
"""
import hashlib,hmac,json,re,sys
from pathlib import Path
from collections import Counter,defaultdict
from itertools import groupby

PINS={'ZL3b':'aba161811f3400c6810d43803f7a3ced5243ea29dd862eeb8c9b1ad144a9e38d','IT2a':'44891f0545382e51a09a607d1f62b88dbfb34acb44b4ca7db56001d54b0e1bd3'}
TAGS=set('*P0 *Pb +P0 +P1 +Pb +Pc +Pr =P0 =Pt @P0 @P1 @Pb'.split())

def sha(x): return hashlib.sha256(x).hexdigest()
def enc(x): return json.dumps(x,ensure_ascii=True,separators=(',',':')).encode()
def fp(k,d,x): return hmac.new(k,d+b'\0'+enc(x),hashlib.sha256).hexdigest()
def require(ok,msg):
    if not ok: raise ValueError(msg)

def scan(raw,source,key):
    require(sha(raw)==PINS[source],'snapshot pin mismatch')
    rows=[]; texts={}; raw_marks={}; page=None; lang='UNKNOWN'; seen=set(); pages=set()
    for number,line in enumerate(raw.decode('utf-8').splitlines(),1):
        if not line.startswith('<'): continue
        head,sep,body=line[1:].partition('>'); require(bool(sep),'malformed header')
        if ',' not in head:
            if re.fullmatch(r'f(?:\d+[rv]\d*|Ros)',head):
                require(head not in pages,'repeated page'); pages.add(head); page=head
                tags=dict(re.findall(r'\$([A-Z])=([^\s>]+)',body)); lang=tags.get('L','UNKNOWN'); lang=lang if lang in ('A','B') else 'UNKNOWN'
            else: require(not head.startswith('f'),'unexpected page')
            continue
        loc,tag=head.split(',',1); match=re.fullmatch(r'(f(?:\d+[rv]\d*|Ros))\.(\d+)',loc)
        require(match and page==match[1] and loc not in seen,'locus identity'); seen.add(loc)
        kind='P' if tag in TAGS else tag[1:2] if tag[1:2] in ('L','C','R') else 'OTHER'
        require(kind=='P' or not re.match(r'^[+@=*/]P',tag),'unknown P tag')
        clean=re.sub(r'<![^>]*>',' ',body); start,end=clean.count('<%>'),clean.count('<$>')
        require(start<=1 and end<=1 and (kind=='P' or not(start or end)),'marker ambiguity')
        # Alternate lexer: substitute recognized markers and alternatives with spaces in one pass.
        t=re.sub(r'<(?:\$|%|-|~|d|@H=[23])>|\[[^\[\]]*\]',' ',clean).translate(str.maketrans('','','{}'))
        tokens=re.findall(r'[A-Za-z]+',t.lower()) if kind=='P' else []
        texts[loc]=tokens; raw_marks[loc]=('<%>' in body,'<$>' in body)
        rows.append(dict(id=loc,page=page,physical=number,index=int(match[2]),kind=kind,currier=lang,start=bool(start),end=bool(end),block=None,first=fp(key,b'first',tokens[0]) if tokens else None,tokens=fp(key,b'stream',tokens) if tokens else None))
    blocks=[]; pairs=[]; historical=[]; old_narrow=0
    for pg,it in groupby(rows,lambda r:r['page']):
        rr=list(it); starts=[i for i,r in enumerate(rr) if r['start']]; ends=[i for i,r in enumerate(rr) if r['end']]
        # Interval-based scanner, not reference producer's streaming state machine.
        require(len(starts)==len(ends) and all(a<=b and (j==0 or ends[j-1]<a) for j,(a,b) in enumerate(zip(starts,ends))),'unresolved intervals')
        for a,b in zip(starts,ends):
            members=rr[a:b+1]; bid=members[0]['id']; blocks.append(dict(id=bid,page=pg,state='COMPLETE',closure='END',members=[r['id'] for r in members]))
            for r in members:r['block']=bid
            for u,v in zip(members,members[1:]):
                if u['first'] and v['first'] and u['currier']==v['currier'] and u['currier'] in ('A','B') and v['physical']==u['physical']+1 and v['index']==u['index']+1:pairs.append([u['id'],v['id']])
        # Historical rule on nonempty P only, raw markers (not comment-stripped).
        pp=[r for r in rr if r['first'] is not None]; op=[j for j,r in enumerate(pp) if raw_marks[r['id']][0]]; cl=[j for j,r in enumerate(pp) if raw_marks[r['id']][1]]
        for i,a in enumerate(op):
            limit=op[i+1]-1 if i+1<len(op) else len(pp)-1
            b=next((x for x in cl if a<=x<=limit),limit); subset=pp[a:b+1]
            if len(subset)>=4 and subset[0]['currier'] in ('A','B'):
                historical.append((pg,tuple(r['id'] for r in subset)))
                if len(subset)<=9 and all(6<=len(texts[r['id']])<=10 for r in subset[:4]):old_narrow+=1
    manifest=dict(schema='TRAINING_GEOMETRY_V1',scope='AUTHORIZED_TRAINING_ONLY',source=source,rows=rows,blocks=blocks,pairs=pairs)
    projected={(b['page'],tuple(k for k in b['members'] if texts[k])) for b in blocks}; old=set(historical)
    require(len(projected)==len(blocks) and len(old)==len(historical),'duplicate geometry')
    ref_hist=set()
    # Separate historical streaming close() replay on cleaned nonempty P rows.
    cur=[]; prev=None
    def close():
        if len(cur)>=4 and len({r['currier'] for r in cur})==1 and cur[0]['currier'] in ('A','B'):ref_hist.add((cur[0]['page'],tuple(r['id'] for r in cur)))
        cur.clear()
    for r in rows:
        if r['first'] is None:continue
        if r['page']!=prev:close();prev=r['page']
        start,end=raw_marks[r['id']]
        if start:close()
        if cur or start:cur.append(r)
        if end:close()
    close()
    stats={'rows':len(rows),'P_nonempty':sum(bool(t) for t in texts.values()),'tokens':sum(map(len,texts.values())),'types':len({w for t in texts.values() for w in t}),'blocks':len(blocks),'eligible_pairs':len(pairs),'P_outside_blocks':sum(r['first'] is not None and r['block'] is None for r in rows),'historical_blocks':len(old),'historical_narrow_blocks':old_narrow,'historical_streaming_interval_symdiff':len(old^ref_hist),'historical_exact_projected_matches':len(projected&old),'structural_only':len(projected-old),'historical_only':len(old-projected)}
    return manifest,stats

def compare(a,b):
    out={}
    for label in ('rows','blocks'):
        x={r['id']:r for r in a[label]}; y={r['id']:r for r in b[label]}
        out[label]={'left_only':len(x.keys()-y.keys()),'right_only':len(y.keys()-x.keys()),'changed':sum(x[k]!=y[k] for k in x.keys()&y.keys())}
    out['pairs_symdiff']=len(set(map(tuple,a['pairs']))^set(map(tuple,b['pairs'])))
    return out

def geometry(m):
    rows={r['id']:r for r in m['rows']}; pairs=set(map(tuple,m['pairs'])); out={}
    for b in m['blocks']:
        mm=b['members']; shape=tuple(i for i in mm if rows[i]['first'] is not None); edge=frozenset((a,c) for a,c in zip(shape,shape[1:]) if (a,c) in pairs)
        out[(b['page'],mm[0],mm[-1])]=(rows[mm[0]]['currier'],shape,edge)
    return out

def main(base):
    key=(base/'key').read_bytes(); require(len(key)>=32,'key length'); report={}; maps={}
    for s in PINS:
        raw=(base/f'{s}-n.txt').read_bytes(); ref_raw=(base/f'{s}-ref.json').read_bytes(); ref=json.loads(ref_raw)
        require(ref['source']==s and ref['scope']=='AUTHORIZED_TRAINING_ONLY','reference scope')
        a,st=scan(raw,s,key); diff=compare(ref,a)
        st['difference']=diff; st['reference_sha256']=sha(ref_raw); candidate=enc(a); st['candidate_sha256']=sha(candidate); (base/f'{s}-candidate.json').write_bytes(candidate); report[s]=st; maps[s]=geometry(a)
    a,b=maps.values(); common=a.keys()&b.keys(); exact=[k for k in common if a[k]==b[k] and a[k][0] in ('A','B')]; folios={re.fullmatch(r'(f\d+)[rv]\d*',k[0])[1] for k in exact if re.fullmatch(r'(f\d+)[rv]\d*',k[0])}; contributing={re.fullmatch(r'(f\d+)[rv]\d*',k[0])[1] for k in exact if a[k][2] and re.fullmatch(r'(f\d+)[rv]\d*',k[0])}
    report['cross']={'common_blocks':len(common),'common_currier':sum(a[k][0]==b[k][0] for k in common),'exact_AB_blocks':len(exact),'exact_pairs':sum(len(a[k][2]) for k in exact),'numeric_folios_represented':len(folios),'numeric_folios_contributing_pairs':len(contributing)}
    report['scope']='TRAINING_STRUCTURE_ONLY_NOT_GATE_EVIDENCE'; report['independent_review']=False; report['gate_ready']=False
    print(json.dumps(report,indent=2,sort_keys=True))
if __name__=='__main__':
    try: main(Path(sys.argv[1]))
    except Exception as e: print('FAIL_CLOSED:',type(e).__name__,file=sys.stderr); sys.exit(1)
