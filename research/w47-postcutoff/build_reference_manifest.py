#!/usr/bin/env python3
"""Private reference-manifest producer. Historical training snapshots only.
No protected identifiers, full originals, scientific endpoints, or gate changes.
The custodian must separately authenticate authorization and the snapshot source.
"""
import argparse
import hashlib
import hmac
import importlib.util
import json
import os
import re
import sys
import tempfile
from pathlib import Path

PINS = {
    'ZL3b': 'aba161811f3400c6810d43803f7a3ced5243ea29dd862eeb8c9b1ad144a9e38d',
    'IT2a': '44891f0545382e51a09a607d1f62b88dbfb34acb44b4ca7db56001d54b0e1bd3',
}
PARSER = '8a614436a2d5dc3cb30c282743929aaa21a379d9da7e691b4277c670ce2a91c5'
HEADER = re.compile(r'^<([^>]+)>[ \t]*(.*)$')
PAGE = re.compile(r'f(?:[0-9]+[rv][0-9]*|Ros)')
LOCUS = re.compile(r'(f(?:[0-9]+[rv][0-9]*|Ros))\.([0-9]+)')
P_TAG = re.compile(r'^[+@=*/]P')
COMMENT = re.compile(r'<![^>]*>')


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def fingerprint(key, domain, value):
    encoded = json.dumps(value, ensure_ascii=True, separators=(',', ':')).encode()
    return hmac.new(key, domain + b'\0' + encoded, hashlib.sha256).hexdigest()


def build(raw, parsed, source, key):
    require(source in PINS and len(key) >= 32, 'invalid source/key')
    canonical = {}
    for r in parsed['records'] + parsed['empty_loci']:
        n = r['physical_line']
        require(n not in canonical, 'duplicate canonical physical row')
        canonical[n] = (r['locus_id'], r.get('tokens', []))
    rows, blocks, seen, pages, matched = [], [], set(), set(), set()
    page, lang, active = None, 'UNKNOWN', None

    def close(reason):
        nonlocal active
        if active is not None:
            active['closure'] = reason
            active['state'] = 'COMPLETE' if reason == 'END' else ('DIVERGENT' if reason == 'START' else 'INCOMPLETE')
            blocks.append(active)
            active = None

    for n, line in enumerate(raw.decode('utf-8', errors='strict').splitlines(), 1):
        m = HEADER.match(line)
        if not m:
            require(not line.startswith('<'), 'malformed header')
            continue
        header, body = m.groups()
        if ',' not in header:
            if PAGE.fullmatch(header):
                close('PAGE')
                require(header not in pages, 'duplicate page')
                pages.add(header); page = header
                values = re.findall(r'\$L=([^\s>]+)', body)
                require(len(values) <= 1, 'ambiguous Currier')
                lang = values[0] if values and values[0] in ('A','B') else 'UNKNOWN'
            else:
                require(not header.startswith('f'), 'unrecognized page header')
            continue
        loc, tag = header.split(',', 1)
        lm = LOCUS.fullmatch(loc)
        require(lm and page == lm.group(1) and int(lm.group(2)) > 0, 'unrecognized locus/page')
        require(loc not in seen, 'duplicate locus')
        seen.add(loc)
        kind = 'P' if P_TAG.match(tag) else (tag[1] if len(tag)>1 and tag[1] in 'LCR' else 'OTHER')
        if kind == 'P':
            require(n in canonical and canonical[n][0] == loc, 'canonical locus mismatch')
            tokens = canonical[n][1]; matched.add(n)
        else:
            require(n not in canonical, 'canonical non-P mismatch')
            tokens = []
        clean = COMMENT.sub(' ', body)
        require(clean.count('<!') == 0, 'malformed inline comment')
        starts, ends = clean.count('<%>'), clean.count('<$>')
        require(starts <= 1 and ends <= 1, 'repeated marker')
        require(kind == 'P' or not(starts or ends), 'non-P marker requires review')
        if starts:
            close('START')
            active = {'id':loc, 'page':page, 'members':[]}
        require(not ends or active is not None, 'orphan end requires review')
        row = dict(id=loc,page=page,physical=n,index=int(lm.group(2)),kind=kind,currier=lang,
                   start=bool(starts),end=bool(ends),block=active['id'] if active else None,
                   first=fingerprint(key,b'first',tokens[0]) if tokens else None,
                   tokens=fingerprint(key,b'stream',tokens) if tokens else None)
        rows.append(row)
        if active is not None:
            active['members'].append(loc)
        if ends:
            close('END')
    close('EOF')
    require(matched == set(canonical) and bool(rows), 'incomplete canonical coverage')
    block_by_id = {b['id']:b for b in blocks}
    pairs = []
    for a,b in zip(rows,rows[1:]):
        if (a['kind']==b['kind']=='P' and a['first'] and b['first'] and a['page']==b['page']
            and a['block'] is not None and a['block']==b['block'] and block_by_id[a['block']]['state']=='COMPLETE'
            and a['currier']==b['currier'] and a['currier'] in ('A','B')
            and b['physical']==a['physical']+1 and b['index']==a['index']+1):
            pairs.append([a['id'],b['id']])
    return dict(schema='TRAINING_GEOMETRY_V1',scope='AUTHORIZED_TRAINING_ONLY',source=source,
                rows=rows,blocks=blocks,pairs=pairs)


def selftest():
    raw = b'<f1r> <! $L=A>\n<f1r.1,*P0> <%>foo\n<f1r.2,*L0> xx\n<f1r.3,*P0> bar<$>\n'
    parsed = {'records':[{'physical_line':2,'locus_id':'f1r.1','tokens':['foo']},
                         {'physical_line':4,'locus_id':'f1r.3','tokens':['bar']}], 'empty_loci':[]}
    a=build(raw,parsed,'ZL3b',b'x'*32)
    require(len(a['rows'])==3 and len(a['blocks'])==1 and not a['pairs'], 'synthetic gap')
    require(a['rows'][0]['first']!=a['rows'][0]['tokens'], 'domain separation')
    require(a==build(raw,parsed,'ZL3b',b'x'*32), 'synthetic determinism')
    for invalid in [raw.replace(b'<%>',b''), raw.replace(b'f1r.2',b'f2r.2')]:
        try: build(invalid,parsed,'ZL3b',b'x'*32)
        except ValueError: pass
        else: raise AssertionError('malformed fixture accepted')
    print('PASS: 5 synthetic producer expectations')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--selftest',action='store_true')
    p.add_argument('--source',choices=tuple(PINS))
    for flag in ('snapshot','parser','key-file','output'):
        p.add_argument('--'+flag,type=Path)
    a=p.parse_args()
    if a.selftest:
        selftest(); return
    require(all((a.source,a.snapshot,a.parser,a.key_file,a.output)), 'missing arguments')
    raw=a.snapshot.read_bytes()
    require(sha(raw)==PINS[a.source], 'historical training snapshot digest mismatch')
    parser_bytes=a.parser.read_bytes()
    require(sha(parser_bytes)==PARSER, 'canonical parser digest mismatch')
    key=a.key_file.read_bytes()
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(tmp)
        trusted_parser=base/'canonical.py'; trusted_parser.write_bytes(parser_bytes)
        spec=importlib.util.spec_from_file_location('rc12',trusted_parser)
        parser=importlib.util.module_from_spec(spec); spec.loader.exec_module(parser)
        require(not parser.run_unit_tests(), 'canonical parser selftest failed')
        snapshot=base/'training.txt'; snapshot.write_bytes(raw)
        parsed=parser.parse_corpus(snapshot,verify_source=False)
        manifest=build(raw,parsed,a.source,key)
    payload=(json.dumps(manifest,sort_keys=True,separators=(',',':'))+'\n').encode()
    fd=os.open(a.output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,'wb') as f: f.write(payload)
    print('PRIVATE_REFERENCE_WRITTEN; independent authorization and comparison still required')


if __name__=='__main__':
    try: main()
    except Exception as exc:
        print('FAIL_CLOSED:',type(exc).__name__,file=sys.stderr)
        sys.exit(1)
