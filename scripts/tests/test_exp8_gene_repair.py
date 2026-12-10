import base64
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import openpyxl
from scripts.app.service import Store, Problem, dump, metric_identity
from scripts.imports import polish_masld as extractor, masld
from scripts.maintenance import repair_exp8_gene as repair
from scripts.tests.test_masld import workbook


class Exp8GeneRepairTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.tmp.name) / 'lab.sqlite')
        self.actor = self.store.create_user('reviewer', 'testing-password-123', role='admin', setup=True)['id']
        w = openpyxl.load_workbook(io.BytesIO(workbook()))
        w['Description - Experiment']['A8'] = 'Experiment 8'
        s = w[repair.SHEET]
        s['N8'] = 'Ilb1'
        s['N6'] = 'fold change'
        s['N9'] = 0
        s['N10'] = None
        b = io.BytesIO()
        w.save(b)
        self.raw = b.getvalue()
        self.sha = hashlib.sha256(self.raw).hexdigest()
        self.uid = self.store.stage('Exp 8.xlsx', base64.b64encode(self.raw).decode(), self.actor, kind='masld')['upload_id']
        self.patches = [patch.object(extractor, 'EXP8_CONFIRMED_SHA256', self.sha),
                        patch.object(repair, 'EXP8_CONFIRMED_SHA256', self.sha)]
        for p in self.patches:
            p.start()
        with self.store.db() as c:
            for mid, exp in [('184', 'Exp8'), ('185', 'Exp8'), ('186', 'Exp9')]:
                c.execute("INSERT INTO mice(mouse_id,group_name,experiment,note,excluded) VALUES(?,'Chow',?,'Preserve memo',1)", (mid, exp))
            for name in ('Ilb1', 'Il1b'):
                meta = dict(name=name, unit='fold change', organ='Liver', gate='', parent_gate='', denominator='')
                c.execute('INSERT INTO metrics(identity,name,unit,organ,gate,parent_gate,denominator) VALUES(?,?,?,?,?,?,?)', (metric_identity(meta, {}), *meta.values()))
            provenance = {}
            for mid, row, value, missing in [('184', 9, 0, ''), ('185', 10, None, 'Blank source cell')]:
                rid = c.execute("INSERT INTO measurements(mouse_id,metric_id,timepoint,replicate,value,missing_reason,upload_id,source_row) VALUES(?,1,'endpoint','1',?,?,?,?)", (mid, value, missing, self.uid, row)).lastrowid
                provenance[str(rid)] = {'record_id': 'original-record', 'sources': [dict(source_file='Exp 8.xlsx', source_sheet=repair.SHEET, source_cell=f'N{row}', source_header='Ilb1', raw_value=value, upload_id=self.uid)]}
            c.execute("INSERT INTO measurements(mouse_id,metric_id,timepoint,replicate,value) VALUES('186',2,'endpoint','1',3.5)")
            c.execute("UPDATE uploads SET status='committed',mapping=? WHERE id=?", (dump({'provenance': provenance, 'measurements': [dict(name='Ilb1', unit='fold change', organ='Liver', column='Ilb1')]}), self.uid))

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def plan(self):
        with self.store.db() as c:
            return repair.plan(self.store, c, self.uid)[0]

    def test_normalization_preserves_values_missing_originals_and_audit(self):
        report = self.plan()
        self.assertEqual(len(report['rows']), 2)
        result = repair.apply(self.store, self.uid, 2, report['token'], 'Owner confirmed Il1b')
        self.assertEqual(result['updated'], 2)
        self.assertEqual(result['missing_preserved'], 1)
        with self.store.db() as c:
            rows = list(c.execute('SELECT metric_id,value,missing_reason,version FROM measurements ORDER BY id'))
            self.assertEqual([tuple(r) for r in rows], [(2, 0, '', 2), (2, None, 'Blank source cell', 2), (2, 3.5, '', 1)])
            self.assertEqual(c.execute('SELECT count(*) FROM metrics').fetchone()[0], 1)
            self.assertTrue(all(tuple(r) == ('Preserve memo', 1) for r in c.execute('SELECT note,excluded FROM mice')))
            upload = c.execute('SELECT original,mapping FROM uploads WHERE id=?', (self.uid,)).fetchone()
            self.assertEqual(upload['original'], self.raw)
            mapping = json.loads(upload['mapping'])
            self.assertEqual(mapping['measurements'][0]['name'], 'Il1b')
            self.assertEqual(mapping['measurements'][0]['column'], 'Ilb1')
            for entry in mapping['provenance'].values():
                source = entry['sources'][0]
                self.assertEqual(source['source_header'], 'Ilb1')
                self.assertEqual(source['gene_symbol_correction']['canonical_symbol'], 'Il1b')
                self.assertEqual(source['gene_symbol_correction']['source_header_cell'], 'N8')
            events = list(c.execute("SELECT before_json,after_json,reason FROM events WHERE entity='measurement'"))
            self.assertEqual(len(events), 2)
            for event in events:
                self.assertEqual(json.loads(event['before_json'])['metric_name'], 'Ilb1')
                self.assertEqual(json.loads(event['after_json'])['metric_name'], 'Il1b')
                self.assertEqual(event['reason'], 'Owner confirmed Il1b')
        report = self.plan()
        self.assertEqual(repair.apply(self.store, self.uid, 0, report['token'], 'Retry')['updated'], 0)

    def test_collision_stale_plan_and_manual_edit_abort(self):
        report = self.plan()
        with self.assertRaises(Problem):
            repair.apply(self.store, self.uid, 2, 'stale-token', 'Stale')
        with self.store.db() as c:
            collision = c.execute("INSERT INTO measurements(mouse_id,metric_id,timepoint,replicate,value) VALUES('184',2,'endpoint','1',0)").lastrowid
        with self.assertRaises(Problem):
            repair.apply(self.store, self.uid, 2, report['token'], 'Collision')
        with self.store.db() as c:
            c.execute('DELETE FROM measurements WHERE id=?', (collision,))
            c.execute('UPDATE measurements SET version=2 WHERE id=1')
        with self.assertRaises(Problem):
            self.plan()
        with self.store.db() as c:
            self.assertEqual(c.execute('SELECT count(*) FROM measurements WHERE metric_id=1').fetchone()[0], 2)
            self.assertEqual(c.execute("SELECT count(*) FROM events WHERE entity='measurement'").fetchone()[0], 0)

    def test_atomic_rollback_on_event_failure(self):
        report = self.plan()
        with patch.object(self.store, 'event', side_effect=RuntimeError('test failure')):
            with self.assertRaises(RuntimeError):
                repair.apply(self.store, self.uid, 2, report['token'], 'Rollback')
        self.assertEqual(self.plan()['token'], report['token'])

    def test_wrong_source_and_wrong_experiment_abort(self):
        with patch.object(repair, 'EXP8_CONFIRMED_SHA256', 'other'):
            with self.assertRaises(Problem):
                self.plan()
        with self.store.db() as c:
            c.execute("UPDATE mice SET experiment='Exp9' WHERE mouse_id='184'")
        with self.assertRaises(Problem):
            self.plan()

    def test_extraction_scope_and_provenance(self):
        w = openpyxl.load_workbook(io.BytesIO(self.raw))
        s = w[repair.SHEET]
        def extract(sha):
            return extractor.extract({'Exp 8.xlsx': w}, {'Exp 8.xlsx': w},
                                     {'184': {'experiment': 'Exp8'}, '185': {'experiment': 'Exp8'}},
                                     [{'file': 'Exp 8.xlsx', 'sha256': sha}], archive_cells=False)
        data = extract(self.sha)
        corrected = [r for r in data['measurements'] if r.get('gene_symbol_correction')]
        self.assertEqual(len(corrected), 2)
        self.assertEqual([r['value'] for r in corrected], [0, None])
        names = {m['name'] for m in data['metrics']}
        self.assertIn('Il1b', names)
        self.assertNotIn('Ilb1', names)
        self.assertTrue(all(r['source_header'] == 'Ilb1' for r in corrected))
        self.assertEqual(s['N8'].value, 'Ilb1')
        self.assertFalse(any(r.get('gene_symbol_correction') for r in extract('other')['measurements']))
        for file, sha, sheet, cell in [('Exp 9.xlsx', self.sha, s.title, s['N8']), ('Exp 8.xlsx', self.sha, 'Other', s['N8']), ('Exp 8.xlsx', self.sha, s.title, s['N9'])]:
            self.assertIsNone(extractor.confirmed_gene_symbol(file, sha, sheet, cell))
        s['N8'] = 'Other gene'
        self.assertIsNone(extractor.confirmed_gene_symbol('Exp 8.xlsx', self.sha, s.title, s['N8']))
        # The normal import adapter must carry the correction into saved provenance.
        with self.store.db() as c:
            c.execute("UPDATE uploads SET status='pending' WHERE id=?", (self.uid,))
            c.execute('DELETE FROM measurements WHERE metric_id=1')
        review = masld.review(self.store, [self.uid], self.actor)
        sources = [source for record in review['records'] for source in record['sources'] if source.get('gene_symbol_correction')]
        self.assertEqual(len(sources), 2)
        self.assertTrue(all(source['source_header'] == 'Ilb1' for source in sources))
