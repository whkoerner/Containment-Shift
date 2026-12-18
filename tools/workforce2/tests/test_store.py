import sys, os, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'app'))
from store import Store

class T(unittest.TestCase):
    def setUp(self): self.s = Store(os.path.join(tempfile.mkdtemp(), 't.db'))
    def test_unapproved_blocked(self):
        self.s.add_concept('pump', 'Pump', {'a': 1})
        with self.assertRaises(PermissionError): self.s.enqueue('gen', {}, concept_id='pump', concept_rev=1)
    def test_approval_bound_to_revision(self):
        self.s.add_concept('pump', 'Pump', {'a': 1}); self.s.approve('pump', 1, 'user')
        self.assertTrue(self.s.is_approved('pump', 1))
        r2 = self.s.add_concept('pump', 'Pump', {'a': 2})
        self.assertFalse(self.s.is_approved('pump', r2))
        with self.assertRaises(PermissionError): self.s.enqueue('gen', {}, concept_id='pump', concept_rev=r2)
    def test_spec_tamper_invalidates(self):
        self.s.add_concept('p', 'P', {'a': 1}); self.s.approve('p', 1, 'user')
        self.s.db.execute("UPDATE concepts SET spec_hash='x' WHERE id='p'"); self.s.db.commit()
        self.assertFalse(self.s.is_approved('p', 1))
    def test_test_assets_allowed_priority_and_retry(self):
        a = self.s.enqueue('gen', {}, priority=9, is_test=True); b = self.s.enqueue('gen', {}, priority=1, is_test=True)
        t = self.s.next_task(); self.assertEqual(t['id'], b)
        self.s.finish(b, 'failed', error='x'); self.assertEqual(self.s.db.execute('select state from tasks where id=?', (b,)).fetchone()[0], 'queued')
        t = self.s.next_task(); self.s.finish(b, 'failed', error='x')
        self.assertEqual(self.s.db.execute('select state from tasks where id=?', (b,)).fetchone()[0], 'failed')  # bounded
    def test_recover_and_revocation(self):
        self.s.add_concept('c', 'C', {}); self.s.approve('c', 1, 'u'); tid = self.s.enqueue('gen', {}, concept_id='c', concept_rev=1)
        self.s.next_task(); self.s.recover()
        self.assertEqual(self.s.db.execute('select state from tasks where id=?', (tid,)).fetchone()[0], 'queued')
        self.s.set_state('c', 1, 'Needs Revision'); self.assertIsNone(self.s.next_task())
unittest.main()
