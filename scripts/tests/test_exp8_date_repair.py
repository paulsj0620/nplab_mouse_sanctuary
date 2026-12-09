import base64,hashlib,io,json,tempfile,unittest
from pathlib import Path
from datetime import datetime
from unittest.mock import patch
import openpyxl
from scripts.app.service import Store,Problem,metric_identity,dump
from scripts.maintenance import repair_exp8_dates as repair
from scripts.imports import polish_masld as extractor

class Exp8DateRepairTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.store=Store(Path(self.tmp.name)/'lab.sqlite')
        actor=self.store.create_user('reviewer','testing-password-123',role='admin',setup=True)['id']
        w=openpyxl.Workbook();w.active.title='Description - Experiment';w.active['A8']='Experiment 8'
        a=w.create_sheet('Available Material for future');a.append([114,'HH1-01019'])
        s=w.create_sheet('Metabolic Biochemical outcomes')
        for row in (43,64):s.cell(row,2,'ID');s.cell(row,3,'Lab-ID');s.cell(row+1,2,'HH1-01019');s.cell(row+1,3,0)
        s['O43']=datetime(2026,1,5);s['O44']=49.2
        s['Q43']=datetime(2025,1,19);s['Q44']=0  # valid zero must survive
        s['R43']=datetime(2025,1,26)  # blank must not become an invented weight
        s['E64']=datetime(2025,2,23);s['E65']=51.9
        b=io.BytesIO();w.save(b);self.raw=b.getvalue();self.sha=hashlib.sha256(self.raw).hexdigest()
        self.uid=self.store.stage('Exp 8.xlsx',base64.b64encode(self.raw).decode(),actor,kind='masld')['upload_id']
        with self.store.db() as c:
            c.execute("INSERT INTO uploads(id,filename,sha256,original,owner,created_at) VALUES('other','other.csv','other',?,?,'2026-12-09')",(b'ID,value\n1,2',actor))
            c.execute("INSERT INTO mice(mouse_id,group_name,experiment,note,excluded) VALUES('114','WD','Exp8','Preserve memo',1)")
            m=dict(name='Body weight',unit='g',organ='',gate='',parent_gate='',denominator='')
            c.execute('INSERT INTO metrics(identity,name,unit,organ,gate,parent_gate,denominator) VALUES(?,?,?,?,?,?,?)',(metric_identity(m,{}),*m.values()))
            self.rid=c.execute("INSERT INTO measurements(mouse_id,metric_id,timepoint,replicate,value,upload_id,source_row) VALUES('114',1,'2025-02-23','1',51.9,?,65)",(self.uid,)).lastrowid
            c.execute("UPDATE uploads SET status='committed',mapping=? WHERE id=?",(dump({'provenance':{str(self.rid):{'sources':[{'source_cell':'E65','source_sheet':s.title}]}}}),self.uid))
        self.patches=[patch.object(repair,'EXP8_CONFIRMED_SHA256',self.sha),patch.object(extractor,'EXP8_CONFIRMED_SHA256',self.sha)]
        for p in self.patches:p.start()
    def tearDown(self):
        for p in self.patches:p.stop()
        self.tmp.cleanup()
    def test_move_restore_zero_blank_audit_preservation_and_idempotence(self):
        with self.store.db() as c:
            r,_=repair.plan(self.store,c,self.uid)
            self.assertEqual({k:len(v) for k,v in r.items()},{'move':1,'new':1,'duplicate':0,'held':1,'conflict':0})
            self.assertEqual(c.execute('SELECT timepoint FROM measurements').fetchone()[0],'2025-02-23')
        self.assertEqual(repair.apply(self.store,self.uid,1,1,'Owner confirmed 2026')['added'],1)
        self.assertEqual(repair.apply(self.store,self.uid,0,0,'Retry'),{'moved':0,'added':0})
        with self.store.db() as c:
            rows=[dict(r) for r in c.execute('SELECT * FROM measurements ORDER BY id')]
            self.assertEqual([(r['timepoint'],r['value'],r['version']) for r in rows],[('2026-02-23',51.9,2),('2026-01-19',0,1)])
            self.assertEqual(c.execute('SELECT original FROM uploads WHERE id=?',(self.uid,)).fetchone()[0],self.raw)
            self.assertEqual(tuple(c.execute('SELECT note,excluded FROM mice').fetchone()),('Preserve memo',1))
            event=c.execute("SELECT before_json,after_json FROM events WHERE entity='measurement' AND action='update'").fetchone()
            self.assertEqual(json.loads(event['before_json'])['timepoint'],'2025-02-23')
            self.assertEqual(json.loads(event['after_json'])['timepoint'],'2026-02-23')
    def test_conflict_stale_and_modified_sources_abort(self):
        with self.assertRaises(Problem):repair.apply(self.store,self.uid,2,1,'Stale count')
        with self.store.db() as c:c.execute('UPDATE measurements SET value=52,version=2')
        with self.assertRaises(Problem):repair.apply(self.store,self.uid,1,1,'Do not overwrite manual edit')
        with self.store.db() as c:
            self.assertEqual(c.execute('SELECT count(*) FROM measurements').fetchone()[0],1)
        with patch.object(repair,'EXP8_CONFIRMED_SHA256','different source'):
            with self.store.db() as c:
                with self.assertRaises(Problem):repair.plan(self.store,c,self.uid)
    def test_date_rule_is_scoped_and_keeps_raw_header(self):
        w=openpyxl.load_workbook(io.BytesIO(self.raw));cell=w['Metabolic Biochemical outcomes']['Q43']
        self.assertEqual(extractor.confirmed_weight_date('Exp 8.xlsx',self.sha,cell.parent.title,cell).year,2026)
        for file,sha,sheet in [('Exp 9.xlsx',self.sha,cell.parent.title),('Exp 8.xlsx','changed',cell.parent.title),('Exp 8.xlsx',self.sha,'Other')]:
            self.assertEqual(extractor.confirmed_weight_date(file,sha,sheet,cell).year,2025)
        self.assertEqual(cell.value.year,2025)
