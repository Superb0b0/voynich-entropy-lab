"""Successor-only, aggregate-only training manifest audit. No corpus reader.
Input bytes and SHA-256 pins must come from an independently authorized channel.
CLI runs only synthetic self-tests; no W47 gate or scientific endpoint.
"""
import hashlib
import json
import re
import unittest
from collections import Counter
from copy import deepcopy

HEX = re.compile(r'[0-9a-f]{64}')
SCHEMA = 'TRAINING_GEOMETRY_V1'


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':')).encode()


def unique(items):
    out = {}
    for key, value in items:
        need(key not in out, 'duplicate JSON key')
        out[key] = value
    return out


def digest(value):
    return isinstance(value, str) and HEX.fullmatch(value) is not None


def load(raw, pin):
    need(digest(pin) and sha(raw) == pin, 'untrusted manifest digest')
    return json.loads(raw, object_pairs_hook=unique)


def validate(m):
    need(isinstance(m, dict) and set(m) == {'schema','scope','source','rows','blocks','pairs'}, 'manifest schema')
    need(m['schema'] == SCHEMA and m['scope'] == 'AUTHORIZED_TRAINING_ONLY', 'scope')
    need(m['source'] in ('ZL3b','IT2a'), 'source')
    need(all(isinstance(m[k], list) for k in ('rows','blocks','pairs')), 'manifest lists')
    rows, order, pages, previous = {}, [], {}, 0
    closed_pages, active_page = set(), None
    for r in m['rows']:
        need(isinstance(r, dict) and set(r) == {'id','page','physical','index','kind','currier','start','end','block','first','tokens'}, 'row schema')
        need(all(isinstance(r[k], str) and r[k] for k in ('id','page')), 'row identity')
        need(type(r['physical']) is int and r['physical'] > previous and type(r['index']) is int and r['index'] > 0, 'physical order')
        need(r['id'] not in rows and r['kind'] in ('P','L','C','R','OTHER'), 'duplicate locus or kind')
        need(r['currier'] in ('A','B','UNKNOWN','MIXED') and pages.setdefault(r['page'], r['currier']) == r['currier'], 'page Currier disagreement')
        need(type(r['start']) is bool and type(r['end']) is bool, 'marker type')
        need(r['block'] is None or isinstance(r['block'], str), 'block reference')
        need((r['first'] is None and r['tokens'] is None) or (r['kind']=='P' and digest(r['first']) and digest(r['tokens'])), 'token fingerprints')
        if r['page'] != active_page:
            need(r['page'] not in closed_pages, 'noncontiguous page')
            if active_page is not None: closed_pages.add(active_page)
            active_page = r['page']
        previous = r['physical']; rows[r['id']] = r; order.append(r)
    need(bool(rows), 'empty rows')
    blocks, ownership = {}, {}
    for b in m['blocks']:
        need(isinstance(b, dict) and set(b) == {'id','page','state','closure','members'}, 'block schema')
        need(isinstance(b['id'], str) and b['id'] and b['id'] not in blocks, 'duplicate block')
        need(b['state'] in ('COMPLETE','INCOMPLETE','DIVERGENT') and b['closure'] in ('END','PAGE','START','EOF','OTHER'), 'block status')
        need(isinstance(b['members'], list) and bool(b['members']), 'empty block')
        last = 0
        for key in b['members']:
            need(isinstance(key,str) and key in rows and key not in ownership, 'missing or repeated block member')
            r = rows[key]
            need(r['page']==b['page'] and r['block']==b['id'] and r['physical']>last, 'block member mismatch')
            ownership[key] = b['id']; last = r['physical']
        members = [rows[k] for k in b['members']]
        complete = (b['closure']=='END' and members[0]['start'] and members[-1]['end']
                    and not any(r['start'] for r in members[1:]) and not any(r['end'] for r in members[:-1]))
        need((b['state']=='COMPLETE') == complete, 'complete block markers')
        blocks[b['id']] = b
    for r in order:
        need(r['block'] == ownership.get(r['id']), 'unaccounted membership')
    # Every physical locus within a block's interval must be accounted for.
    for b in blocks.values():
        lo,hi = (rows[b['members'][j]]['physical'] for j in (0,-1))
        need([r['id'] for r in order if lo<=r['physical']<=hi]==b['members'], 'interleaved block or unaccounted interior locus')
    # Adjacent nonempty P candidates; precedence is explicit and mutually exclusive.
    candidates = [r for r in order if r['kind']=='P' and r['first'] is not None]
    pairs, exclusions = [], Counter()
    for a,b in zip(candidates,candidates[1:]):
        if a['page'] != b['page']: reason = 'page_boundary'
        elif a['block'] is None or b['block'] is None: reason = 'outside_block'
        elif a['block'] != b['block']: reason = 'block_boundary'
        elif blocks[a['block']]['state'] != 'COMPLETE': reason = 'noncomplete_block'
        elif a['currier'] not in ('A','B'): reason = 'currier'
        elif b['physical'] != a['physical']+1: reason = 'physical_gap_or_interposed'
        elif b['index'] != a['index']+1: reason = 'locus_index_gap'
        else:
            pairs.append([a['id'],b['id']]); continue
        exclusions[reason] += 1
    need(m['pairs']==pairs, 'pair list disagreement')
    need(len(pairs)+sum(exclusions.values())==max(0,len(candidates)-1), 'candidate accounting')
    return {'rows':len(rows),'blocks':len(blocks),'P_nonempty':len(candidates),'pairs':len(pairs),
            'excluded_candidates':dict(sorted(exclusions.items())),
            'block_states':dict(sorted(Counter(b['state'] for b in blocks.values()).items()))}


def compare(reference_raw, candidate_raw, reference_pin, candidate_pin):
    """No IDs, token fingerprints, or manifest contents in the returned report."""
    a,b = load(reference_raw,reference_pin),load(candidate_raw,candidate_pin)
    sa,sb = validate(a),validate(b)
    need(a['source']==b['source'], 'compare within one transcription')
    diffs = {}
    for key, ident in [('rows','id'),('blocks','id')]:
        x,y = ({r[ident]:r for r in m[key]} for m in (a,b))
        diffs[key] = {'reference_only':len(x.keys()-y.keys()),'candidate_only':len(y.keys()-x.keys()),
                      'changed':sum(x[k]!=y[k] for k in x.keys()&y.keys())}
    x,y = (set(map(tuple,m['pairs'])) for m in (a,b))
    diffs['pairs'] = {'reference_only':len(x-y),'candidate_only':len(y-x)}
    match = all(v==0 for group in diffs.values() for v in group.values())
    return {'status':'MATCH' if match else 'DIFFERENCES','scope':'TRAINING_STRUCTURE_ONLY_NOT_GATE_EVIDENCE',
            'reference':sa,'candidate':sb,'differences':diffs}


def historical_reconcile(raw, pin, historical_raw, historical_pin):
    """Check a separately authorized historical geometry list against replay on supplied rows.
    Replay uses the manifest's cleaned nonempty P geometry, not the historical tokenizer.
    """
    m=load(raw,pin); validate(m)
    ref=load(historical_raw,historical_pin)
    need(isinstance(ref,dict) and set(ref)=={'scope','source','blocks'} and ref['scope']==m['scope']
         and ref['source']==m['source'] and isinstance(ref['blocks'],list), 'historical schema')
    rows={r['id']:r for r in m['rows']}
    old=[]; cur=[]; page=None
    def close():
        if len(cur)>=4 and len({r['currier'] for r in cur})==1 and cur[0]['currier'] in ('A','B'):
            old.append((cur[0]['page'],tuple(r['id'] for r in cur)))
        cur.clear()
    for r in m['rows']:
        if r['kind']!='P' or r['first'] is None: continue
        if page!=r['page']: close(); page=r['page']
        if r['start']: close()
        if cur or r['start']: cur.append(r)
        if r['end']: close()
    close()
    expected=set(); used=set()
    for b in ref['blocks']:
        need(isinstance(b,dict) and set(b)=={'page','members'} and isinstance(b['members'],list)
             and len(b['members'])>=4, 'historical block schema')
        ids=b['members']; last=0
        for k in ids:
            need(isinstance(k,str) and k in rows and k not in used, 'historical member identity')
            r=rows[k]
            need(r['page']==b['page'] and r['kind']=='P' and r['first'] is not None and r['physical']>last, 'historical member geometry')
            used.add(k); last=r['physical']
        need(len({rows[k]['currier'] for k in ids})==1 and rows[ids[0]]['currier'] in ('A','B'), 'historical Currier')
        expected.add((b['page'],tuple(ids)))
    replay=set(old)
    structural={(b['page'],tuple(k for k in b['members'] if rows[k]['kind']=='P' and rows[k]['first'] is not None)) for b in m['blocks']}
    need(len(structural)==len(m['blocks']), 'ambiguous structural projection')
    return {'scope':'TRAINING_STRUCTURE_ONLY_NOT_GATE_EVIDENCE', 'historical_replay':len(replay),
            'historical_reference':len(expected), 'historical_reference_only':len(expected-replay),
            'historical_replay_only':len(replay-expected), 'structural':len(structural),
            'exact_projected_structural_historical':len(structural&expected),
            'structural_only':len(structural-expected), 'historical_only':len(expected-structural),
            'status':'MATCH' if replay==expected else 'DIFFERENCES'}


def cross_map(z_raw, i_raw, z_pin, i_pin):
    """Block-scoped matching; compare geometry, never token identity across transcriptions."""
    z,i = load(z_raw,z_pin),load(i_raw,i_pin)
    validate(z); validate(i)
    need(z['source']=='ZL3b' and i['source']=='IT2a', 'cross source order')
    def geometry(m):
        rows={r['id']:r for r in m['rows']}
        edges={tuple(pair) for pair in m['pairs']}
        out={}
        for b in m['blocks']:
            if b['state']!='COMPLETE': continue
            members=b['members']; key=(b['page'],members[0],members[-1])
            need(key not in out, 'duplicate cross-map boundary')
            shape=tuple(k for k in members if rows[k]['kind']=='P' and rows[k]['first'] is not None)
            edge_set=frozenset((a,c) for a,c in zip(shape,shape[1:]) if (a,c) in edges)
            out[key]=(rows[members[0]]['currier'],shape,edge_set)
        return out
    a,b=geometry(z),geometry(i)
    common=a.keys()&b.keys()
    exact=[k for k in common if a[k]==b[k] and a[k][0] in ('A','B')]
    contributing=set(); exceptional=0
    for k in exact:
        if a[k][2]:
            match=re.fullmatch(r'(f[0-9]+)[rv][0-9]*',k[0])
            if match: contributing.add(match.group(1))
            else: exceptional+=1
    return {'scope':'TRAINING_STRUCTURE_ONLY_NOT_GATE_EVIDENCE', 'common_boundaries':len(common),
            'ZL3b_only_boundaries':len(a.keys()-b.keys()), 'IT2a_only_boundaries':len(b.keys()-a.keys()),
            'exact_AB_blocks':len(exact), 'other_common_blocks':len(common)-len(exact),
            'exact_AB_pairs':sum(len(a[k][2]) for k in exact),
            'contributing_numeric_folios':len(contributing), 'exceptional_contributing_blocks':exceptional}


def fixture():
    rows=[]
    for i in range(1,5):
        rows.append(dict(id=f'x{i}',page='synthetic',physical=i,index=i,kind='P',currier='A',
                         start=i==1,end=i==4,block='b',first=sha(b'artificial'),tokens=sha(b'artificial stream')))
    return dict(schema=SCHEMA,scope='AUTHORIZED_TRAINING_ONLY',source='ZL3b',rows=rows,
                blocks=[dict(id='b',page='synthetic',state='COMPLETE',closure='END',members=[r['id'] for r in rows])],
                pairs=[[f'x{i}',f'x{i+1}'] for i in range(1,4)])


class Tests(unittest.TestCase):
    def compare(self,a,b):
        x,y=canonical(a),canonical(b)
        return compare(x,y,sha(x),sha(y))
    def test_exact(self):
        a=fixture(); self.assertEqual(self.compare(a,a)['status'],'MATCH')
    def test_token_change(self):
        a=fixture(); b=deepcopy(a); b['rows'][0]['tokens']=sha(b'changed')
        self.assertEqual(self.compare(a,b)['differences']['rows']['changed'],1)
    def test_bad_pin(self):
        raw=canonical(fixture())
        with self.assertRaises(ValueError): compare(raw,raw,'0'*64,sha(raw))
    def test_duplicate_locus(self):
        a=fixture(); a['rows'][1]['id']=a['rows'][0]['id']
        with self.assertRaises(ValueError): validate(a)
    def test_duplicate_json(self):
        raw=b'{"a":1,"a":2}'
        with self.assertRaises(ValueError): load(raw,sha(raw))
    def test_missing_pair(self):
        a=fixture(); a['pairs'].pop()
        with self.assertRaises(ValueError): validate(a)
    def test_interposed(self):
        a=fixture(); a['rows'][1].update(kind='L',first=None,tokens=None); a['pairs']=[['x3','x4']]
        self.assertEqual(validate(a)['excluded_candidates'],{'physical_gap_or_interposed':1})
    def test_empty_P(self):
        a=fixture(); a['rows'][1].update(first=None,tokens=None); a['pairs']=[['x3','x4']]
        self.assertEqual(validate(a)['excluded_candidates'],{'physical_gap_or_interposed':1})
    def test_outside_block(self):
        a=fixture(); a['rows'][0].update(block=None,start=False); a['rows'][1]['start']=True
        a['blocks'][0]['members'].pop(0); a['pairs'].pop(0)
        self.assertEqual(validate(a)['excluded_candidates'],{'outside_block':1})
    def test_invalid_boundary(self):
        a=fixture(); a['rows'][1]['start']=True
        with self.assertRaises(ValueError): validate(a)
    def test_wrong_block(self):
        a=fixture(); a['rows'][0]['block']='missing'
        with self.assertRaises(ValueError): validate(a)
    def test_incomplete(self):
        a=fixture(); a['blocks'][0].update(state='INCOMPLETE',closure='EOF'); a['rows'][-1]['end']=False; a['pairs']=[]
        self.assertEqual(validate(a)['excluded_candidates'],{'noncomplete_block':3})
    def test_wrong_source(self):
        a=fixture(); b=deepcopy(a); b['source']='IT2a'
        with self.assertRaises(ValueError): self.compare(a,b)
    def test_index_gap(self):
        a=fixture(); a['rows'][-1]['index']=9; a['pairs'].pop()
        self.assertEqual(validate(a)['excluded_candidates'],{'locus_index_gap':1})
    def test_no_ids_in_output(self):
        a=fixture(); out=canonical(self.compare(a,a))
        self.assertNotIn(b'x1',out); self.assertNotIn(sha(b'artificial').encode(),out)

    def test_interleaved_block(self):
        a=fixture(); a['rows'][1]['block']=None; a['blocks'][0]['members'].remove('x2'); a['pairs']=[['x3','x4']]
        with self.assertRaises(ValueError): validate(a)
    def test_cross_geometry(self):
        a=fixture(); b=deepcopy(a); b['source']='IT2a'; b['rows'][0]['tokens']=sha(b'other stream')
        x,y=canonical(a),canonical(b); r=cross_map(x,y,sha(x),sha(y))
        self.assertEqual((r['exact_AB_blocks'],r['exact_AB_pairs']),(1,3))
        self.assertEqual(r['exceptional_contributing_blocks'],1)
    def test_cross_mismatch(self):
        a=fixture(); b=deepcopy(a); b['source']='IT2a'; b['rows'][1].update(first=None,tokens=None); b['pairs']=[['x3','x4']]
        x,y=canonical(a),canonical(b); r=cross_map(x,y,sha(x),sha(y))
        self.assertEqual((r['common_boundaries'],r['exact_AB_blocks'],r['exact_AB_pairs']),(1,0,0))

    def test_historical_match(self):
        a=fixture(); h={'scope':a['scope'],'source':a['source'],'blocks':[{'page':'synthetic','members':['x1','x2','x3','x4']}]}
        x,y=canonical(a),canonical(h); r=historical_reconcile(x,sha(x),y,sha(y))
        self.assertEqual((r['status'],r['exact_projected_structural_historical']),('MATCH',1))
    def test_historical_missing(self):
        a=fixture(); h={'scope':a['scope'],'source':a['source'],'blocks':[]}
        x,y=canonical(a),canonical(h); r=historical_reconcile(x,sha(x),y,sha(y))
        self.assertEqual((r['status'],r['historical_replay_only']),('DIFFERENCES',1))
    def test_false_incomplete(self):
        a=fixture(); a['blocks'][0]['state']='INCOMPLETE'; a['pairs']=[]
        with self.assertRaises(ValueError): validate(a)


if __name__ == '__main__':
    unittest.main(verbosity=2)
