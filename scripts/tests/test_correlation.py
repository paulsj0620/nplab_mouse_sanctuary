import copy,json,tempfile,unittest
from pathlib import Path
from scripts.app.service import Store,Problem
from scripts.app.strains import strain_for_id,migrate_strains
from scripts.statistics.correlation import dataset,analyze

def sample():
    mice=[dict(mouse_id=str(i),experiment='Exp 9',diet='Chow' if i<4 else 'WD',weeks='36',group_name='',excluded=0,strain='Foxp3 YFP-cre') for i in range(1,7)]
    metrics=[dict(id=1,name='Frequency',gate='CD4/Total Treg',unit='%',identity=json.dumps({'panel':'T Cell Panel'})),dict(id=2,name='HE',gate='',unit='%',identity='{}')]
    rows=[dict(id=10*j+i,mouse_id=str(i),metric_id=j,timepoint='endpoint',replicate=1,value=v) for j,vs in [(1,[1,2,3,4,5,6]),(2,[1,3,2,5,4,6])] for i,v in enumerate(vs,1)]
    return dict(mice=mice,metrics=metrics,measurements=rows)

def calculate(s,**changes):
    catalog,values=dataset(s);keys=[f['key'] for f in catalog['features']]
    request=dict(revision=catalog['revision'],mouse_ids=[m['mouse_id'] for m in catalog['mice']],x=[keys[0]],y=[keys[1]])
    request.update(changes)
    return analyze(catalog,values,request,Problem)

class CorrelationTests(unittest.TestCase):
    def test_known_pearson_and_mouse_pairing(self):
        s=sample();s['measurements'][6:]=reversed(s['measurements'][6:]);r=calculate(s);c=r['cells'][0]
        self.assertAlmostEqual(c['r'],.8857142857142857);self.assertAlmostEqual(c['p'],.01884548104956266);self.assertEqual(c['n'],6)
        self.assertEqual(next(p for p in c['points'] if p['mouse_id']=='2')['y'],3)
        self.assertEqual(len(c['trend']),40);self.assertTrue(all(p['low']<=p['y']<=p['high'] for p in c['trend']))
    def test_null_zero_and_global_exclusion(self):
        s=sample();s['mice'][0]['excluded']=1;s['measurements'][1]['value']=None;s['measurements'][2]['value']=0
        r=calculate(s);c=r['cells'][0];self.assertEqual(c['n'],4);self.assertEqual(r['globally_excluded_n'],1)
        self.assertEqual(next(p for p in c['points'] if p['mouse_id']=='3')['x'],0)
        self.assertEqual(c['omitted'],[dict(mouse_id='2',reason='missing paired value')])
    def test_duplicate_is_not_an_additional_mouse(self):
        s=sample();s['measurements'].append(dict(s['measurements'][0],id=99,value=2))
        c=calculate(s)['cells'][0];self.assertEqual(c['n'],5);self.assertEqual(c['omitted'][0]['reason'],'multiple observations')
    def test_timepoint_replicate_and_panel_separation(self):
        s=sample();s['measurements'] += [dict(s['measurements'][0],id=99,timepoint='2 dpi'),dict(s['measurements'][0],id=100,replicate=2)]
        c,_=dataset(s);self.assertEqual(len(c['features']),4);self.assertEqual({f['panel'] for f in c['features']},{'T Cell Panel','Histology'})
    def test_constant_small_n_and_self_are_unavailable(self):
        s=sample()
        for r in s['measurements'][:6]:r['value']=1
        self.assertEqual(calculate(s)['cells'][0]['status'],'unavailable')
        self.assertEqual(calculate(sample(),mouse_ids=['1','2'])['cells'][0]['status'],'unavailable')
        c,_=dataset(sample());k=c['features'][0]['key'];self.assertEqual(calculate(sample(),y=[k])['tests'],0)
    def test_bh_counts_symmetric_pair_once(self):
        c,_=dataset(sample());keys=[f['key'] for f in c['features']];r=calculate(sample(),x=keys,y=keys)
        self.assertEqual(r['tests'],1);valid=[c for c in r['cells'] if c['status']=='ok'];self.assertEqual(len(valid),2)
        for c in valid:self.assertAlmostEqual(c['q'],c['p'])
    def test_mixed_strains_require_acknowledgement(self):
        s=sample();s['mice'][0]['strain']='C57BL/6'
        with self.assertRaises(Problem) as e:calculate(s)
        self.assertEqual(e.exception.status,422);self.assertEqual(calculate(s,acknowledge_mixed_strains=True)['included_n'],6)
    def test_stale_and_invalid_requests(self):
        with self.assertRaises(Problem) as e:calculate(sample(),revision='stale')
        self.assertEqual(e.exception.status,409)
        for change in [dict(mouse_ids=['unknown']),dict(mouse_ids=['1','1']),dict(x=['missing']),dict(x=[])]:
            with self.assertRaises(Problem):calculate(sample(),**change)
    def test_infection_dpi_and_unknown_ids(self):
        infection={'studies':[{'name':'H2','records':[{'mouse_id':'HH2-4','group':'A','weights':[{'day':0,'weight':20}]},{'mouse_id':'HH2-5','perakakis_id':'209','group':'B','weights':[{'day':0,'weight':22}]}]}]}
        c,_=dataset(sample(),infection);m={m['mouse_id']:m for m in c['mice']}
        self.assertEqual(m['HH2-4']['strain'],'');self.assertEqual(m['209']['strain'],'C57BL/6')
        self.assertEqual([f['timepoint'] for f in c['features'] if f['panel']=='Infection body weight'],['0 dpi'])
    def test_id_boundary_import_edit_and_idempotence(self):
        self.assertEqual(strain_for_id('183'),'Foxp3 YFP-cre');self.assertEqual(strain_for_id('184'),'C57BL/6');self.assertEqual(strain_for_id('HH2-183'),'')
        with tempfile.TemporaryDirectory() as d:
            store=Store(Path(d)/'lab.sqlite');admin=store.create_user('tester','test-password-strong',role='admin',setup=True)['id']
            with store.db() as c:
                c.execute("INSERT INTO mice(mouse_id,group_name,experiment,weeks,diet,note,version,excluded,strain) VALUES ('183','Chow','Exp 9','36','','',1,0,'Foxp3 YFP-cre')")
            before=store.snapshot();events=len(store.audit());migrate_strains(store)
            self.assertEqual(store.snapshot(),before);self.assertEqual(len(store.audit()),events)
            store.edit_mouse('183',{'version':1,'strain':'Verified strain','reason':'metadata correction'},admin)
            self.assertEqual(store.snapshot()['mice'][0]['strain'],'Verified strain')
            self.assertEqual(json.loads(store.audit()[0]['after_json'])['strain'],'Verified strain')
    def test_legacy_migration_preserves_values_and_is_repeatable(self):
        with tempfile.TemporaryDirectory() as d:
            store=Store(Path(d)/'lab.sqlite')
            with store.db() as c:
                c.execute('ALTER TABLE mice DROP COLUMN strain')
                for mid in ['183','184','HH2-1']:c.execute("INSERT INTO mice(mouse_id,group_name,experiment,weeks,diet,note,version,excluded) VALUES (?,'','','','','',1,0)",(mid,))
            migrate_strains(store);m={m['mouse_id']:m for m in store.snapshot()['mice']}
            self.assertEqual(m['183']['strain'],'Foxp3 YFP-cre');self.assertEqual(m['184']['strain'],'C57BL/6');self.assertEqual(m['HH2-1']['strain'],'')
            self.assertEqual(m['183']['version'],2);before=store.snapshot();migrate_strains(store);self.assertEqual(store.snapshot(),before)

if __name__=='__main__':unittest.main()

class CorrelationHTTPTests(unittest.TestCase):
    def test_auth_csrf_analysis_and_unchanged_sources(self):
        import base64,http.client,threading
        from scripts.app.server import make_server
        with tempfile.TemporaryDirectory() as d:
            store=Store(Path(d)/'lab.sqlite');admin=store.create_user('tester','test-password-strong',role='admin',setup=True)['id']
            raw='id,group,x,y\n1,A,1,1\n2,A,2,3\n3,A,3,2\n4,A,4,5\n5,A,5,4\n6,A,6,6\n'
            upload=store.stage('test.csv',base64.b64encode(raw.encode()).decode(),admin)
            store.commit_import(upload['upload_id'],{'id_column':'id','group_column':'group','measurements':[{'column':k,'name':k,'unit':'a.u.','timepoint':'endpoint'} for k in ['x','y']]},admin,'Fixture')
            server=make_server('127.0.0.1',0,store.path);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                token,user=store.login('tester','test-password-strong');before=store.snapshot();events=len(store.audit())
                def request(path,body=None,authenticated=True,csrf=user['csrf']):
                    conn=http.client.HTTPConnection('127.0.0.1',server.server_port)
                    headers={'Content-Type':'application/json','X-CSRF-Token':csrf}
                    if authenticated:headers['Cookie']='lab_session='+token
                    conn.request('GET' if body is None else 'POST',path,None if body is None else json.dumps(body),headers)
                    response=conn.getresponse();value=(response.status,json.loads(response.read()));conn.close();return value
                self.assertEqual(request('/api/correlation/catalog',authenticated=False)[0],401)
                status,catalog=request('/api/correlation/catalog');self.assertEqual(status,200)
                payload=dict(revision=catalog['revision'],mouse_ids=[m['mouse_id'] for m in catalog['mice']],x=[catalog['features'][0]['key']],y=[catalog['features'][1]['key']])
                self.assertEqual(request('/api/correlation/analyze',payload,csrf='wrong')[0],403)
                status,result=request('/api/correlation/analyze',payload);self.assertEqual(status,200);self.assertEqual(result['cells'][0]['n'],6)
                self.assertEqual(store.snapshot(),before);self.assertEqual(len(store.audit()),events)
            finally:server.shutdown();server.server_close();thread.join()
