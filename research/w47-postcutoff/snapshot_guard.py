"""Successor-only snapshot integrity primitive; not a W47 authorization gate.
Trusted pins and receipt digest must come from an external reviewed channel.
No network calls, corpus parsing or scientific computation.
"""
import hashlib
import json
import os
import re
import stat
import tempfile
import unittest
from pathlib import Path


NAMES = ('ZL3b-n.txt', 'IT2a-n.txt')
HEX = re.compile(r'[0-9a-f]{64}')


class Rejected(ValueError):
    pass


def require(condition, reason):
    if not condition:
        raise Rejected(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def valid_digest(value):
    return isinstance(value, str) and HEX.fullmatch(value) is not None


def unique_object(items):
    obj = {}
    for key, value in items:
        require(key not in obj, 'duplicate JSON key')
        obj[key] = value
    return obj


def strict_json(raw):
    try:
        return json.loads(raw, object_pairs_hook=unique_object)
    except (UnicodeError, json.JSONDecodeError):
        raise Rejected('invalid JSON') from None


def validate_snapshot(root, receipt_bytes, trusted_receipt_sha, trusted_pins, run_id, head):
    """Return verified snapshot bytes, not paths; caller must use those same bytes.

    This is a local integrity check, NOT proof of external receipt authenticity,
    partition provenance, or OS-level isolation. Root must be a private immutable
    staging directory under a separate enforced sandbox.
    """
    require(valid_digest(trusted_receipt_sha) and digest(receipt_bytes) == trusted_receipt_sha,
            'untrusted receipt')
    require(isinstance(trusted_pins, dict) and set(trusted_pins) == set(NAMES), 'invalid trusted pins')
    for pin in trusted_pins.values():
        require(isinstance(pin, dict) and set(pin) == {'original_sha256', 'training_sha256'}
                and all(valid_digest(v) for v in pin.values()), 'invalid trusted pin')
    receipt = strict_json(receipt_bytes)
    require(isinstance(receipt, dict) and set(receipt) == {'schema', 'scope', 'run_id', 'head', 'manifest_sha256'},
            'invalid receipt schema')
    require(type(receipt['schema']) is int and receipt['schema'] == 1
            and receipt['scope'] == 'TRAINING_ONLY_TWO_TRANSCRIPTIONS'
            and isinstance(run_id, str) and run_id.isdecimal()
            and isinstance(head, str) and re.fullmatch(r'[0-9a-f]{40}', head) is not None
            and receipt['run_id'] == run_id and receipt['head'] == head
            and valid_digest(receipt['manifest_sha256']), 'receipt context mismatch')
    root = Path(root)
    require(root.is_dir() and not root.is_symlink(), 'invalid snapshot root')
    require({p.name for p in root.iterdir()} == {'data', 'report'}, 'unexpected snapshot root entries')
    for folder, expected in [('data', set(NAMES)), ('report', {'input-manifest.json'})]:
        directory = root / folder
        require(directory.is_dir() and not directory.is_symlink(), 'invalid snapshot directory')
        require({p.name for p in directory.iterdir()} == expected, 'unexpected snapshot entries')
    def read_regular(path):
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, 'rb') as f:
                info = os.fstat(f.fileno())
                require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1, 'unsafe snapshot file')
                return f.read()
        except OSError:
            raise Rejected('unreadable snapshot file') from None
    raw = read_regular(root / 'report' / 'input-manifest.json')
    require(digest(raw) == receipt['manifest_sha256'], 'manifest receipt mismatch')
    manifest = strict_json(raw)
    require(isinstance(manifest, dict) and manifest.get('scope') == receipt['scope']
            and manifest.get('protected_contents_exported') is False
            and manifest.get('scientific_test_executed') is False, 'invalid manifest scope')
    sources = manifest.get('source')
    require(isinstance(sources, dict) and set(sources) == set(NAMES), 'invalid manifest sources')
    result = {}
    for name in NAMES:
        row = sources[name]
        pin = trusted_pins[name]
        require(isinstance(row, dict) and all(row.get(k) == v for k, v in pin.items()), 'source pin mismatch')
        data = read_regular(root / 'data' / name)
        require(type(row.get('training_bytes')) is int and row['training_bytes'] == len(data)
                and len(data) > 0 and digest(data) == pin['training_sha256'], 'snapshot digest or size mismatch')
        result[name] = data
    return result


class SyntheticTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / 'data').mkdir()
        (self.root / 'report').mkdir()
        self.pins = {}
        self.manifest = {'scope': 'TRAINING_ONLY_TWO_TRANSCRIPTIONS', 'source': {},
                         'protected_contents_exported': False, 'scientific_test_executed': False}
        for name in NAMES:
            data = ('artificial fixture ' + name).encode()
            (self.root / 'data' / name).write_bytes(data)
            self.pins[name] = {'original_sha256': digest(b'fictional original'), 'training_sha256': digest(data)}
            self.manifest['source'][name] = dict(self.pins[name], training_bytes=len(data))
        self.receipt = {'schema': 1, 'scope': self.manifest['scope'], 'run_id': '123', 'head': 'a'*40}
        self.seal()

    def seal(self):
        raw = json.dumps(self.manifest).encode()
        (self.root / 'report' / 'input-manifest.json').write_bytes(raw)
        self.receipt['manifest_sha256'] = digest(raw)
        self.receipt_bytes = json.dumps(self.receipt).encode()
        self.receipt_sha = digest(self.receipt_bytes)

    def check(self, run_id='123', head='a'*40):
        return validate_snapshot(self.root, self.receipt_bytes, self.receipt_sha, self.pins, run_id, head)

    def test_valid(self):
        self.assertEqual(set(self.check()), set(NAMES))

    def test_changed_data(self):
        (self.root / 'data' / NAMES[0]).write_bytes(b'changed')
        with self.assertRaises(Rejected): self.check()

    def test_rewritten_manifest_and_receipt(self):
        data = b'changed'
        (self.root / 'data' / NAMES[0]).write_bytes(data)
        self.manifest['source'][NAMES[0]].update(training_sha256=digest(data), training_bytes=len(data))
        self.seal()
        with self.assertRaises(Rejected): self.check()

    def test_changed_original_pin(self):
        self.manifest['source'][NAMES[0]]['original_sha256'] = digest(b'other original')
        self.seal()
        with self.assertRaises(Rejected): self.check()

    def test_manifest_not_bound(self):
        (self.root / 'report' / 'input-manifest.json').write_bytes(b'{}')
        with self.assertRaises(Rejected): self.check()

    def test_receipt_not_bound(self):
        self.receipt_bytes += b' '
        with self.assertRaises(Rejected): self.check()

    def test_wrong_run(self):
        with self.assertRaises(Rejected): self.check(run_id='124')

    def test_wrong_head(self):
        with self.assertRaises(Rejected): self.check(head='b'*40)

    def test_extra_file(self):
        (self.root / 'data' / 'unexpected.txt').write_bytes(b'artificial')
        with self.assertRaises(Rejected): self.check()

    def test_missing_file(self):
        (self.root / 'data' / NAMES[0]).unlink()
        with self.assertRaises(Rejected): self.check()

    def test_symlink(self):
        path = self.root / 'data' / NAMES[0]
        path.unlink()
        path.symlink_to(self.root / 'data' / NAMES[1])
        with self.assertRaises(Rejected): self.check()

    def test_hardlink(self):
        path = self.root / 'data' / NAMES[0]
        with tempfile.TemporaryDirectory() as external:
            os.link(path, Path(external) / 'alias')
            with self.assertRaises(Rejected): self.check()

    def test_duplicate_json_keys(self):
        with self.assertRaises(Rejected): strict_json(b'{"a":1,"a":2}')

    def test_scope_claim(self):
        self.manifest['protected_contents_exported'] = True
        self.seal()
        with self.assertRaises(Rejected): self.check()


if __name__ == '__main__':
    unittest.main(verbosity=2)
