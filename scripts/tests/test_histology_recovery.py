import base64,hashlib,io,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import openpyxl
from scripts.app.service import Store,Problem,metric_identity
from scripts.maintenance import recover_histology as recovery

class HistologyRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.store=Store(Path(self.tmp.name)/'lab.sqlite')
        self.actor=self.store.create_user('reviewer','testing-password-123',role='admin',setup=True)['id']
        w=openpyxl.Workbook();w.active.title='Sheet1';s=w.active
        s.append(['Exp','Mouse number','weeks, diet','Note','PSR','HE',None,None,'Exp','Mouse number','weeks, diet','Note','PSR','HE'])
        s.append(['Exp 1',1,'Chow','Tumor',0,2,None,None,'Exp 2',2,'WD','Dead',3,None])
        w.create_sheet('Sheet1_t120')['A1']='A different definition must not be used'
        out=io.BytesIO();w.save(out);self.raw=out.getvalue();self.sha=hashlib.sha256(self.raw).hexdigest()
        self.uid=self.store.stage('mouse info with histo mean.xlsx',base64.b64encode(self.raw).decode(),self.actor)['upload_id']
        with self.store.db() as c:
            for mid,exp in [('1','Exp1'),('2','Exp2')]:c.execute("INSERT INTO mice(mouse_id,group_name,experiment,note,excluded) VALUES(?,'Chow',?,'Keep manual note',1)",(mid,exp))
            for name in ('PSR','HE'):
                meta=dict(name=name,unit='%',organ='Liver',gate='',parent_gate='',denominator='')
                c.execute('INSERT INTO metrics(identity,name,unit,organ,gate,parent_gate,denominator) VALUES(?,?,?,?,?,?,?)',(metric_identity(meta,{}),*meta.values()))
            c.execute("INSERT INTO measurements(mouse_id,metric_id,timepoint,replicate,value) VALUES('1',2,'endpoint','1',2)")
    def tearDown(self):self.tmp.cleanup()
    def test_append_only_zero_blank_provenance_and_idempotence(self):
        with patch.object(recovery,'CONFIRMED_SHA256',self.sha):
            with self.store.db() as c:
                report,_=recovery.plan(self.store,c,self.uid)
                self.assertEqual({k:len(v) for k,v in report.items()},{'new':2,'duplicates':1,'conflicts':0,'missing':1})
                self.assertEqual(c.execute('SELECT count(*) FROM measurements').fetchone()[0],1)
            result=recovery.recover(self.store,self.uid,2,'Confirmed recovery')
            self.assertEqual(result['measurements'],2)
            self.assertEqual(recovery.recover(self.store,self.uid,0,'Retry')['measurements'],0)
        with self.store.db() as c:
            self.assertEqual([r[0] for r in c.execute('SELECT value FROM measurements ORDER BY id')],[2,0,3])
            self.assertEqual(c.execute('SELECT original FROM uploads').fetchone()[0],self.raw)
            self.assertTrue(all(r['note']=='Keep manual note' and r['excluded']==1 for r in c.execute('SELECT * FROM mice')))
            import json
            mapping=json.loads(c.execute('SELECT mapping FROM uploads').fetchone()[0])
            self.assertEqual({r['source_cell'] for r in mapping['provenance'].values()},{'E2','M2'})
            self.assertEqual(c.execute("SELECT count(*) FROM events WHERE entity='measurement'").fetchone()[0],2)
    def test_guards_abort_without_partial_writes(self):
        with self.assertRaises(Problem):recovery.recover(self.store,self.uid,2,'Unconfirmed bytes')
        with patch.object(recovery,'CONFIRMED_SHA256',self.sha):
            with self.assertRaises(Problem):recovery.recover(self.store,self.uid,3,'Wrong count')
            with self.store.db() as c:c.execute('UPDATE measurements SET value=9')
            with self.assertRaises(Problem):recovery.recover(self.store,self.uid,2,'Conflicting existing value')
        with self.store.db() as c:
            self.assertEqual(c.execute('SELECT count(*) FROM measurements').fetchone()[0],1)
            self.assertEqual(c.execute('SELECT status FROM uploads').fetchone()[0],'pending')
