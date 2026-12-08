import base64
import io
import tempfile
import unittest
from pathlib import Path
import openpyxl
from scripts.app.service import Store, Problem
from scripts.imports import masld


def workbook(values=(0,None), formula=False, unknown=False, shift=0):
    w=openpyxl.Workbook();w.active.title='Description - Experiment';w.active['A8']='Experiment 2'
    for name in ('Available Material for future','Metabolic Biochemical outcomes','Liver Histology and genes','FACS panels Liver','FACS panels Gut','Neutrophil panels'):
        w.create_sheet(name)
    s=w['Liver Histology and genes'];s.cell(8+shift,3,'PSR positive area');s.cell(8+shift,4,'Lipid droplet in HE')
    for i,value in enumerate(values,9+shift):
        s.cell(i,1,184+i-(9+shift));s.cell(i,2,'Chow');s.cell(i,3,value);s.cell(i,4,0.5)
    if formula:s.cell(9+shift,3,'=1+1')
    if unknown:s.cell(9+shift,1,999)
    out=io.BytesIO();w.save(out);return out.getvalue()


class MasldTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.store=Store(Path(self.tmp.name)/'lab.sqlite')
        self.actor=self.store.create_user('reviewer','testing-password-123',role='admin',setup=True)['id']
        with self.store.db() as c:
            for mid in ('184','185'):c.execute("INSERT INTO mice(mouse_id,group_name,experiment,diet) VALUES(?,'Chow','Exp2','Chow')",(mid,))
    def tearDown(self):self.tmp.cleanup()
    def stage(self,raw=None,filename='Exp 2.xlsx'):
        return self.store.stage(filename,base64.b64encode(raw if raw is not None else workbook()).decode(),self.actor,kind='masld')['upload_id']
    def counts(self):
        with self.store.db() as c:return [c.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ('mice','metrics','measurements','events')]
    def test_dynamic_roster_shifted_header_zero_missing_and_no_preview_writes(self):
        raw=workbook(shift=3);uid=self.stage(raw);before=self.counts();r=masld.review(self.store,[uid],self.actor)
        self.assertEqual(self.counts(),before);self.assertEqual(r['summary']['ready'],3);self.assertEqual(r['summary']['missing'],1)
        self.assertEqual({x['source_cell'] for x in r['records']},{'C12','D12','C13','D13'})
        result=masld.commit(self.store,[uid],self.actor,r['review_token'],'Reviewed source coverage',True)
        self.assertEqual(result['measurements'],4)
        with self.store.db() as c:
            values=[r[0] for r in c.execute('SELECT value FROM measurements')]
            self.assertIn(0,values);self.assertIn(None,values)
            self.assertEqual(c.execute('SELECT original FROM uploads WHERE id=?',(uid,)).fetchone()[0],raw)
            import json
            m=json.loads(c.execute('SELECT mapping FROM uploads WHERE id=?',(uid,)).fetchone()[0]);self.assertEqual(len(m['provenance']),4)
            self.assertEqual({v['sources'][0]['source_cell'] for v in m['provenance'].values()},{'C12','D12','C13','D13'})
    def test_repeat_skip_and_changed_value_conflict_never_overwrite(self):
        uid=self.stage();r=masld.review(self.store,[uid],self.actor);masld.commit(self.store,[uid],self.actor,r['review_token'],'first',True)
        uid=self.stage();r=masld.review(self.store,[uid],self.actor);self.assertEqual(r['summary']['duplicate'],4);self.assertEqual(r['summary']['saveable'],0)
        with self.assertRaises(Problem):masld.commit(self.store,[uid],self.actor,r['review_token'],'repeat',True)
        uid=self.stage(workbook((8,2)));r=masld.review(self.store,[uid],self.actor)
        self.assertEqual(r['summary']['conflict'],2);self.assertEqual(r['summary']['duplicate'],2)
        self.assertEqual(sorted(x['existing_value'] or 0 for x in r['records'] if x['status']=='conflict'),[0,0])
        self.assertEqual(self.counts()[2],4)
    def test_unknown_ids_formula_held_and_partial_ack_required(self):
        uid=self.stage(workbook(formula=True,unknown=True));r=masld.review(self.store,[uid],self.actor)
        self.assertEqual(r['summary']['review'],2);self.assertEqual(r['summary']['saveable'],2)
        self.assertTrue(any('SOURCE_FORMULA_REQUIRES_REVIEW' in x['reasons'] for x in r['records']))
        before=self.counts()
        with self.assertRaises(Problem):masld.commit(self.store,[uid],self.actor,r['review_token'],'not acknowledged')
        self.assertEqual(self.counts(),before)
        masld.commit(self.store,[uid],self.actor,r['review_token'],'only validated',True);self.assertEqual(self.counts()[2],2)
    def test_stale_token_owner_role_and_pending_status(self):
        uid=self.stage();r=masld.review(self.store,[uid],self.actor)
        other=self.store.create_user('another','testing-password-456',actor=self.actor)['id']
        with self.assertRaises(Problem):masld.review(self.store,[uid],other)
        with self.assertRaises(Problem):masld.commit(self.store,[uid],self.actor,r['review_token'],'stale',True)
        fresh=masld.review(self.store,[uid],self.actor)
        with self.store.db() as c:c.execute("UPDATE mice SET experiment='Exp3' WHERE mouse_id='184'")
        with self.assertRaises(Problem):masld.commit(self.store,[uid],self.actor,fresh['review_token'],'state changed without event',True)
        with self.store.db() as c:c.execute("UPDATE users SET role='viewer' WHERE id=?",(self.actor,))
        with self.assertRaises(Problem):masld.review(self.store,[uid],self.actor)
    def test_invalid_filenames_and_duplicate_batch_ids(self):
        with self.assertRaises(Problem):self.stage(filename='../Exp 2.xlsx')
        uid=self.stage()
        with self.assertRaises(Problem):masld.review(self.store,[uid,uid],self.actor)
        raw=workbook((2,3));other=self.stage(raw)
        with self.assertRaises(Problem):masld.review(self.store,[uid,other],self.actor)
    def test_unsupported_numeric_sheet_is_visible(self):
        w=openpyxl.load_workbook(io.BytesIO(workbook()));w.create_sheet('Microbiome')['D20']=12
        out=io.BytesIO();w.save(out);uid=self.stage(out.getvalue());r=masld.review(self.store,[uid],self.actor)
        entry=next(x for x in r['coverage'] if x['sheet']=='Microbiome')
        self.assertEqual(entry['observations'],0);self.assertEqual(entry['unmapped_numeric_cells'],['D20'])
        self.assertTrue(any(i['code']=='UNMAPPED_NUMERIC_CELLS' and i['sheet']=='Microbiome' for i in r['issues']))
    def test_frequency_percent_and_source_conflicts(self):
        w=openpyxl.load_workbook(io.BytesIO(workbook()));s=w['FACS panels Liver']
        s.append(['T cell panel']);s.append([None,'Frequency','Cells/CD4 | Freq. of Parent'])
        s.append([None,184,0.25]);s['C3'].number_format='0.00%'
        s.append([None,184,0.5]);s['C4'].number_format='0.00%'
        out=io.BytesIO();w.save(out);uid=self.stage(out.getvalue());r=masld.review(self.store,[uid],self.actor)
        facs=[x for x in r['records'] if x['metric']=='Frequency'];self.assertEqual({x['value'] for x in facs},{25,50})
        self.assertTrue(all(x['status']=='conflict' for x in facs));self.assertEqual(r['summary']['saveable'],4)


class MasldHTTPTests(unittest.TestCase):
    setUp=MasldTests.setUp
    tearDown=MasldTests.tearDown
    def test_routes_csrf_review_and_commit(self):
        import http.client,json,threading
        from scripts.app.server import make_server
        server=make_server('127.0.0.1',0,self.store.path);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        token,user=self.store.login('reviewer','testing-password-123')
        def request(path,body,csrf=None):
            conn=http.client.HTTPConnection('127.0.0.1',server.server_port)
            conn.request('POST',path,json.dumps(body),{'Content-Type':'application/json','Cookie':'lab_session='+token,'X-CSRF-Token':user['csrf'] if csrf is None else csrf})
            response=conn.getresponse();result=response.status,json.loads(response.read());conn.close();return result
        try:
            self.assertEqual(request('/api/masld/review',{'upload_ids':[]},'wrong')[0],403)
            status,staged=request('/api/upload',{'filename':'Exp 2.xlsx','kind':'masld','content':base64.b64encode(workbook()).decode()});self.assertEqual(status,201)
            body={'upload_ids':[staged['upload_id']]};status,r=request('/api/masld/review',body);self.assertEqual(status,200)
            self.assertEqual(r['summary']['saveable'],4)
            status,result=request('/api/masld/import',{**body,'review_token':r['review_token'],'reason':'HTTP review','acknowledge_held':True});self.assertEqual(status,201);self.assertEqual(result['measurements'],4)
            self.assertEqual(request('/api/masld/review',body)[0],409)
        finally:server.shutdown();server.server_close();thread.join()
