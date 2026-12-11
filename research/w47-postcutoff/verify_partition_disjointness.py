#!/usr/bin/env python3
"""Custodian-only check: no original corpus, HOLDOUT.md content or scientific endpoint.
Does not reveal page IDs, policy HMACs or key. Use pinned policy and snapshots.
A PASS establishes nonintersection with the approved HMAC policy, not completeness
of the training split, temporal independence, or permission to reopen W47.
"""
import argparse, hashlib, hmac, json, os, re, sys, unittest, zipfile
from pathlib import Path
POLICY_PIN='fe42da3f9302edcc653c106ce8dd3953280a4233d0e38d53a17b637dd0878b1f'
ZIP_PIN='13703a3b71ae72c94e945cc6b33cc7ff2e6c140404ad22584314dd08604184da'
PINS={'data/ZL3b-n.txt':'aba161811f3400c6810d43803f7a3ced5243ea29dd862eeb8c9b1ad144a9e38d','data/IT2a-n.txt':'44891f0545382e51a09a607d1f62b88dbfb34acb44b4ca7db56001d54b0e1bd3','report/input-manifest.json':'5ee8e370849e14ce9e94f62f91c9f2003f0dee7ffadf2e7a57289000d43bb359'}
PAGE=re.compile(r'f[0-9]+[rv][0-9]*')
LOCUS=re.compile(r'(f[0-9]+[rv][0-9]*)\.[0-9]+')
HEADER=re.compile(r'^<([^>]+)>[ \t]*(.*)$')
HEX64=re.compile('[0-9a-f]{64}')
def need(ok,reason):
 if not ok: raise ValueError(reason)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def unique(pairs):
 result={}
 for k,v in pairs:need(k not in result,'duplicate JSON field');result[k]=v
 return result
def decode(raw):return json.loads(raw,object_pairs_hook=unique)
def load_policy(raw,key,blob,pin=POLICY_PIN):
 need(sha(raw)==pin,'policy pin')
 need(len(key)>=32,'key length')
 d=decode(raw)
 need(set(d)=={'schema','schema_version','algorithm','normalization','identifier_pattern','source','identifier_count','hmac_sha256'},'policy fields')
 need(d['schema']=='voynich-protected-page-hmac-manifest' and type(d['schema_version']) is int and d['schema_version']==1 and d['algorithm']=='HMAC-SHA-256','policy schema')
 need(d['normalization']=='exact case-sensitive capture; no additional normalization; deduplicated' and d['identifier_pattern']==r"['\"](f\d+[rv]\d*)['\"]",'policy normalization')
 src=d['source'];need(set(src)=={'path','commit','git_blob_sha1','file_sha256'} and src['path']=='HOLDOUT.md' and re.fullmatch('[0-9a-f]{40}',src['commit']) and HEX64.fullmatch(src['file_sha256']),'policy source')
 need(re.fullmatch('[0-9a-f]{40}',blob) and hmac.compare_digest(src['git_blob_sha1'],blob),'holdout tree metadata mismatch')
 values=d['hmac_sha256'];need(isinstance(values,list) and values and all(isinstance(v,str) and HEX64.fullmatch(v) for v in values),'policy entries')
 need(values==sorted(set(values)) and type(d['identifier_count']) is int and len(values)==d['identifier_count'],'policy count')
 return set(values)
def page_ids(raw):
 pages=set();page=None;loci=0
 for line in raw.decode('utf-8',errors='strict').splitlines():
  m=HEADER.match(line)
  if not m:
   need(not line.startswith('<f'),'malformed page/locus header');continue
  tag,body=m.groups()
  if ',' not in tag:
   if PAGE.fullmatch(tag):
    need(tag not in pages,'repeated page');pages.add(tag);page=tag
   else:need(not tag.startswith('f'),'unrecognized or special page')
   continue
  loc,_=tag.split(',',1);mm=LOCUS.fullmatch(loc)
  need(mm is not None and mm.group(1)==page,'locus outside matching page');loci+=1
 need(bool(pages) and loci>0,'empty snapshot');return pages,loci
def compare(raw,protected,key):
 pages,loci=page_ids(raw)
 overlap=sum(hmac.new(key,p.encode(),hashlib.sha256).hexdigest() in protected for p in pages)
 return {'numeric_pages':len(pages),'locus_rows':loci,'protected_overlap':overlap}
def verify(archive,policy,key,blob):
 # A wrong key would make every membership test falsely negative. Require the
 # custodian to prove the key against at least one known protected page inside
 # the existing approved policy ceremony; do not supply a protected ID here.
 # The external key attestation is an operational prerequisite, not this script's claim.
 need(sha(archive.read_bytes())==ZIP_PIN,'archive pin')
 protected=load_policy(policy.read_bytes(),key,blob)
 with zipfile.ZipFile(archive) as z:
  need(len(z.infolist())==len(PINS) and {i.filename for i in z.infolist()}==set(PINS),'archive members')
  data={n:z.read(n) for n in PINS}
  need(all(sha(data[n])==v for n,v in PINS.items()),'file pin')
  report={n.rsplit('/',1)[1]:compare(data[n],protected,key) for n in PINS if n.startswith('data/')}
 return {'scope':'TRAINING_PARTITION_NONINTERSECTION_ONLY','checks':report,'policy_sha256':POLICY_PIN,'archive_sha256':ZIP_PIN,'key_authenticated_by_this_program':False,'status':'OVERLAP_DETECTED' if any(r['protected_overlap'] for r in report.values()) else 'ZERO_OVERLAP_CONDITIONAL_ON_AUTHENTICATED_KEY','gate_ready':False}
class Tests(unittest.TestCase):
 def setUp(self):self.key=b'x'*32;self.raw=b'<f1r> <! $L=A>\n<f1r.1,*P0> <%>foo<$>\n';self.protected={hmac.new(self.key,b'f1r',hashlib.sha256).hexdigest()}
 def test_overlap(self):self.assertEqual(compare(self.raw,self.protected,self.key)['protected_overlap'],1)
 def test_nonintersection(self):self.assertEqual(compare(self.raw.replace(b'f1r',b'f2r'),self.protected,self.key)['protected_overlap'],0)
 def test_malformed(self):
  with self.assertRaises(ValueError):page_ids(self.raw.replace(b'f1r>',b'f1x>'))
 def test_mismatched_page(self):
  with self.assertRaises(ValueError):page_ids(self.raw.replace(b'f1r.1',b'f2r.1'))
 def test_special(self):
  with self.assertRaises(ValueError):page_ids(self.raw.replace(b'f1r',b'fRos'))
 def test_duplicate(self):
  with self.assertRaises(ValueError):page_ids(self.raw+self.raw)
if __name__=='__main__':
 if sys.argv[1:]==['--selftest']:unittest.main(argv=[sys.argv[0]],verbosity=2)
 else:
  p=argparse.ArgumentParser(description=__doc__);p.add_argument('--archive',type=Path,required=True);p.add_argument('--policy',type=Path,required=True);p.add_argument('--holdout-blob',required=True);a=p.parse_args()
  try:
   key=os.environ.pop('VOY_HOLDOUT_HMAC_KEY','').encode();r=verify(a.archive,a.policy,key,a.holdout_blob);print(json.dumps(r,sort_keys=True));sys.exit(1 if r['status']=='OVERLAP_DETECTED' else 0)
  except Exception as e:print('FAIL_CLOSED:',type(e).__name__,file=sys.stderr);sys.exit(1)
