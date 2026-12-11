"""Post-cutoff engineering helper. Synthetic self-test only; no corpus reader.
Compare two separately prepared, authorized training-only geometry manifests.
No locus IDs or words are emitted. Never use as W47 gate evidence.
"""
from collections import Counter


def historical_blocks(rows):
    """Replay historical close() on already-cleaned nonempty P geometry rows."""
    out, cur, seen = [], [], set()
    page = None
    def close():
        if len(cur) >= 4 and len({r['lang'] for r in cur}) == 1 and cur[0]['lang'] in ('A', 'B'):
            out.append((cur[0]['page'], tuple(r['locus'] for r in cur)))
        cur.clear()
    for r in rows:
        key = (r['page'], r['locus'])
        if key in seen or type(r['starts']) is not bool or type(r['ends']) is not bool:
            raise ValueError('invalid historical geometry')
        seen.add(key)
        if r['page'] != page:
            close()
            page = r['page']
        if r['starts']:
            close()
        if cur or r['starts']:
            cur.append(r)
        if r['ends']:
            close()
    close()
    return out


def reconcile(structural, historical):
    """Block keys are (page, ordered tuple of locus IDs), including incomplete blocks."""
    def index(blocks):
        keys, owner = set(), {}
        for page, loci in blocks:
            if not isinstance(loci, tuple) or not loci or (page, loci) in keys:
                raise ValueError('invalid block geometry')
            keys.add((page, loci))
            for locus in loci:
                if (page, locus) in owner:
                    raise ValueError('duplicate locus in population')
                owner[page, locus] = (page, loci)
        return keys, owner
    raw, owners = index(structural)
    old, _ = index(historical)
    reasons = Counter()
    for page, loci in old - raw:
        covered = {owners.get((page, locus)) for locus in loci}
        if None in covered:
            reasons['historical_locus_outside_structural'] += 1
        elif len(covered) > 1:
            reasons['historical_spans_structural_blocks'] += 1
        else:
            reasons['historical_boundary_or_order_difference'] += 1
    return {'structural': len(raw), 'historical': len(old), 'exact': len(raw & old),
            'structural_only': len(raw - old), 'historical_only': len(old - raw),
            'historical_only_reasons': dict(sorted(reasons.items())),
            'status': 'GEOMETRY_AUDIT_ONLY_NOT_GATE_EVIDENCE'}


def selftest():
    def rows(page, n, lang='A', end=True):
        return [dict(page=page, locus=str(i), lang=lang, starts=i == 0,
                     ends=end and i == n - 1) for i in range(n)]
    old = historical_blocks(rows('a', 4) + rows('b', 3) + rows('c', 5, 'X') + rows('d', 4, end=False))
    assert old == [('a', ('0','1','2','3')), ('d', ('0','1','2','3'))]
    raw = [('a', ('0','1','2','3')), ('b', ('0','1','2')), ('d', ('0','1','2','3','4'))]
    r = reconcile(raw, old)
    assert (r['exact'], r['structural_only'], r['historical_only']) == (1, 2, 1)
    assert r['historical_only_reasons'] == {'historical_boundary_or_order_difference': 1}
    r = reconcile([('a', ('0','1')), ('a', ('2','3'))], [('a', ('0','1','2','3'))])
    assert r['historical_only_reasons'] == {'historical_spans_structural_blocks': 1}
    r = reconcile([], [('a', ('0','1','2','3'))])
    assert r['historical_only_reasons'] == {'historical_locus_outside_structural': 1}
    for invalid in [lambda: reconcile([('a', ('0','0'))], []),
                    lambda: historical_blocks(rows('a',4)+rows('a',4))]:
        try:
            invalid()
        except ValueError:
            pass
        else:
            raise AssertionError('duplicate accepted')
    print('PASS: 6 synthetic reconciliation checks; no manuscript inputs')


if __name__ == '__main__':
    selftest()
