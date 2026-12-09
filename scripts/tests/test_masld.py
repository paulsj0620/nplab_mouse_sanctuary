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
    def test_confirmed_exp4_date_preserves_source_and_other_holds(self):
        import datetime as dt
        from scripts.imports import polish_masld as parser
        w=openpyxl.Workbook();w.active.title='Description - Experiment';w.active['A8']='Experiment 4'
        a=w.create_sheet('Available Material for future');a.append([31,'HH1-00031'])
        sheet=w.create_sheet('Metabolic Biochemical outcomes')
        sheet['B33']='ID';sheet['C33']='Lab-ID';sheet['B34']='HH1-00031';sheet['C34']=31
        for cell,value in [('O33',dt.datetime(2025,6,23)),('P33',dt.datetime(1900,1,28,12)),('Q33',dt.datetime(2025,7,7)),('O34',30),('P34',0),('Q34',31)]:sheet[cell]=value
        def run(roster,sha=parser.EXP4_CONFIRMED_SHA256):
            return parser.extract({'Exp 4.xlsx':w},{'Exp 4.xlsx':w},roster,[{'file':'Exp 4.xlsx','sha256':sha}],archive_cells=False)
        rows=run({'31':{'experiment':'Exp4'}})['measurements']
        self.assertEqual([x['timepoint'] for x in rows],['2025-06-23','2025-07-01','2025-07-07'])
        self.assertTrue(all(x['status']=='ready' for x in rows))
        self.assertEqual(rows[1]['value'],0)
        correction=rows[1]['date_correction']
        self.assertEqual(correction['corrected_date'],'2025-07-01')
        self.assertIn('1900-01-28',correction['original_date'])
        self.assertEqual(correction['reason'],parser.EXP4_DATE_REASON)
        self.assertEqual(correction['source_sha256'],parser.EXP4_CONFIRMED_SHA256)
        self.assertNotIn('date_correction',rows[0]);self.assertNotIn('date_correction',rows[2])
        self.assertEqual(sheet['P33'].value,dt.datetime(1900,1,28,12))
        held=run({})['measurements']
        self.assertTrue(all('ID_NOT_IN_ROSTER_OR_AMBIGUOUS' in x['review_reason'] for x in held))
        self.assertTrue(all('DATE_' not in x['review_reason'] for x in held))
        unchanged=run({'31':{'experiment':'Exp4'}},'changed bytes')['measurements']
        self.assertTrue(all('DATE_TIMELINE_REQUIRES_REVIEW' in x['review_reason'] for x in unchanged))
        self.assertEqual(unchanged[1]['timepoint'],'1900-01-28')
        for file,sha,name in [('Exp 9.xlsx',parser.EXP4_CONFIRMED_SHA256,sheet.title),('Exp 4.xlsx','changed',sheet.title),('Exp 4.xlsx',parser.EXP4_CONFIRMED_SHA256,'Other')]:
            self.assertEqual(parser.confirmed_weight_date(file,sha,name,sheet['P33']),sheet['P33'].value)
        sheet['P34']=dt.datetime(1900,1,28,12)
        self.assertEqual(parser.confirmed_weight_date('Exp 4.xlsx',parser.EXP4_CONFIRMED_SHA256,sheet.title,sheet['P34']),sheet['P34'].value)
        sheet['P33']=dt.datetime(1900,1,29,12)
        self.assertEqual(parser.confirmed_weight_date('Exp 4.xlsx',parser.EXP4_CONFIRMED_SHA256,sheet.title,sheet['P33']),sheet['P33'].value)

    def test_exp9_confirmed_dates_clear_inversion_and_keep_other_holds(self):
        import datetime as dt
        from scripts.imports import polish_masld as parser
        w=openpyxl.Workbook();w.active.title='Description - Experiment';w.active['A8']='Experiment 9'
        a=w.create_sheet('Available Material for future');a.append([184,'HH1-00001'])
        sheet=w.create_sheet('Metabolic Biochemical outcomes')
        sheet['B4']='ID';sheet['C4']='Lab-ID';sheet['B5']='HH1-00001';sheet['C5']=184
        for cell,value in [('F4',dt.datetime(2025,10,13)),('G4',20.1),('H4',27.1),('L4',dt.datetime(2026,11,24)),('R4',dt.datetime(2026,1,5)),('F5',30),('G5',31),('H5',32),('L5',33),('R5',34),('M4',1.12),('M5',35)]:sheet[cell]=value
        def run(sha):
            return parser.extract({'Exp 9.xlsx':w},{'Exp 9.xlsx':w},{'184':{'experiment':'Exp9'}},[{'file':'Exp 9.xlsx','sha256':sha}],archive_cells=False)
        rows={x['source_header_cell']:x for x in run(parser.EXP9_CONFIRMED_SHA256)['measurements']}
        self.assertEqual((rows['G4']['timepoint'],rows['H4']['timepoint']),('2025-10-20','2025-10-27'))
        self.assertEqual((rows['G4']['value'],rows['H4']['value']),(31,32))
        for cell in ('G4','H4'):
            self.assertEqual(rows[cell]['date_correction']['reason'],parser.EXP9_DATE_REASON)
            self.assertEqual(rows[cell]['date_correction']['source_sha256'],parser.EXP9_CONFIRMED_SHA256)
        self.assertTrue(all('DATE_TIMELINE_REQUIRES_REVIEW' not in x['review_reason'] for x in rows.values()))
        self.assertTrue(all(rows[k]['status']=='ready' for k in ('F4','G4','H4','L4','R4')))
        self.assertIn('DATE_YEAR_UNSPECIFIED',rows['M4']['review_reason'])
        self.assertEqual(rows['L4']['timepoint'],'2025-11-24');self.assertEqual(rows['R4']['timepoint'],'2026-01-05')
        self.assertEqual(rows['L4']['date_correction']['reason'],parser.EXP9_L4_DATE_REASON)
        self.assertEqual(rows['L4']['date_correction']['original_date'],'2026-11-24 00:00:00')
        self.assertEqual(sheet['L4'].value,dt.datetime(2026,11,24))
        self.assertNotIn('date_correction',rows['R4'])
        self.assertEqual((sheet['G4'].value,sheet['H4'].value),(20.1,27.1))
        untouched={x['source_header_cell']:x for x in run('changed')['measurements']}
        self.assertEqual(untouched['G4']['timepoint'],'source-date:20.1')
        self.assertEqual(untouched['H4']['timepoint'],'source-date:27.1')
        self.assertEqual(untouched['L4']['timepoint'],'2026-11-24')
        self.assertIn('DATE_TIMELINE_REQUIRES_REVIEW',untouched['L4']['review_reason'])
        for file,sha,name in [('Exp 4.xlsx',parser.EXP9_CONFIRMED_SHA256,sheet.title),('Exp 9.xlsx','changed',sheet.title),('Exp 9.xlsx',parser.EXP9_CONFIRMED_SHA256,'Other')]:
            self.assertEqual(parser.confirmed_weight_date(file,sha,name,sheet['L4']),dt.datetime(2026,11,24))
        sheet['L4']=dt.datetime(2026,11,23)
        self.assertEqual(parser.confirmed_weight_date('Exp 9.xlsx',parser.EXP9_CONFIRMED_SHA256,sheet.title,sheet['L4']),dt.datetime(2026,11,23))
        sheet['L4']=dt.datetime(2026,11,24)
        for file,sha,name in [('Exp 4.xlsx',parser.EXP9_CONFIRMED_SHA256,sheet.title),('Exp 9.xlsx','changed',sheet.title),('Exp 9.xlsx',parser.EXP9_CONFIRMED_SHA256,'Other')]:
            self.assertEqual(parser.confirmed_weight_date(file,sha,name,sheet['G4']),20.1)
        sheet['I4']=20.1
        self.assertEqual(parser.confirmed_weight_date('Exp 9.xlsx',parser.EXP9_CONFIRMED_SHA256,sheet.title,sheet['I4']),20.1)
        sheet['G4']=20.2
        self.assertEqual(parser.confirmed_weight_date('Exp 9.xlsx',parser.EXP9_CONFIRMED_SHA256,sheet.title,sheet['G4']),20.2)

    def test_shifted_weight_headers_all_blocks_and_contradictory_timeline(self):
        import datetime as dt
        w=openpyxl.load_workbook(io.BytesIO(workbook()));s=w['Metabolic Biochemical outcomes']
        a=w['Available Material for future'];a.append([184,'HH1-00001']);a.append([185,'HH1-00002'])
        for hr,date in [(4,dt.datetime(2025,10,6)),(9,dt.datetime(2026,1,5)),(14,dt.datetime(2026,2,16))]:
            for col,value in enumerate(['ID','Lab-ID','Cage','Group',date,'13.4'],1):s.cell(hr,col,value)
            for r,alias in [(hr+1,'HH1-00001'),(hr+2,'HH1-00002')]:
                s.cell(r,1,alias);s.cell(r,2,r);s.cell(r,5,20+r);s.cell(r,6,r)
        s['G4']=dt.datetime(2026,11,24);s['G5']=40;s['G6']=41
        s['G14']='Liver';s['G15']=1;s['G16']=0
        s['G8']='End'  # Annotation outside the sample block is not a measurement.
        out=io.BytesIO();w.save(out);uid=self.stage(out.getvalue());report=masld.review(self.store,[uid],self.actor)
        rows=[r for r in report['records'] if r['source_sheet']==s.title]
        self.assertEqual(len(rows),16)
        self.assertTrue(all(r['status'] in ('review','conflict') for r in rows))
        self.assertEqual({r['mouse_id'] for r in rows},{'184','185'})
        self.assertEqual(len([r for r in rows if 'DATE_TIMELINE_REQUIRES_REVIEW' in r['reasons']]),8)
        self.assertTrue(any(r['status']=='conflict' for r in rows))
        self.assertTrue(all(r['sources'][0]['source_header_cell'] for r in rows))
        self.assertTrue(any(r['value']==0 for r in rows))
        self.assertNotIn('G8',{r['source_cell'] for r in rows})

    def test_blank_ids_in_parallel_glucose_tables_are_held_not_skipped(self):
        w=openpyxl.load_workbook(io.BytesIO(workbook()));s=w['Metabolic Biochemical outcomes']
        s['A20']='ITT';s['M20']='OGTT'
        for start in (2,14):
            s.cell(21,start,'ID');s.cell(21,start+1,'Bodyweight')
            for col,minute in enumerate([0,15,30,60,90,120],start+3):s.cell(21,col,minute)
            s.cell(22,start+1,25);s.cell(22,start+3,0);s.cell(22,start+4,7)
        s['J23']='injektion glucose'  # A prose note is not a missing-ID sample.
        out=io.BytesIO();w.save(out);report=masld.review(self.store,[self.stage(out.getvalue())],self.actor)
        rows=[r for r in report['records'] if r['source_sheet']==s.title]
        self.assertEqual(len(rows),14)
        self.assertTrue(all(r['status']=='review' and not r['mouse_id'] and 'MISSING_MOUSE_ID' in r['reasons'] for r in rows))
        self.assertEqual({r['source_id_cell'] for r in rows},{'B22','N22'})
        self.assertEqual(sum(r['value']==0 for r in rows),2)
        self.assertEqual(sum(r['value'] is None for r in rows),8)
        self.assertEqual(len([x for x in report['issues'] if x['code']=='MISSING_MOUSE_ID' and x['cell']]),2)

    def test_wrong_roster_experiment_and_theme_condition_legend_are_visible(self):
        w=openpyxl.load_workbook(io.BytesIO(workbook()));a=w['Available Material for future']
        a.append([184,'HH1-00001'])
        with self.store.db() as c:c.execute("UPDATE mice SET experiment='Exp3' WHERE mouse_id='184'")
        s=w['Liver Histology and genes'];s['C5']='mouse which has tumor'
        fill=openpyxl.styles.PatternFill('solid',fgColor=openpyxl.styles.Color(theme=5,tint=.8))
        s['C5'].fill=fill;s['A10'].fill=fill
        out=io.BytesIO();w.save(out);report=masld.review(self.store,[self.stage(out.getvalue())],self.actor)
        self.assertTrue(any(x['code']=='ROSTER_EXPERIMENT_MISMATCH' and x['mouse_id']=='184' for x in report['issues']))
        notes=[x for x in report['issues'] if x['code']=='SOURCE_CONDITION_LEGEND_REQUIRES_REVIEW']
        self.assertEqual(len(notes),1);self.assertEqual(notes[0]['mouse_id'],'185')
        self.assertTrue(all(r['status'] in ('ready','missing') for r in report['records'] if r['mouse_id']=='185'))
        with self.store.db() as c:self.assertEqual(c.execute("SELECT note FROM mice WHERE mouse_id='185'").fetchone()[0],'')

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
    def test_annotated_histology_ids_are_split_held_and_never_merged(self):
        w=openpyxl.load_workbook(io.BytesIO(workbook()));s=w['Liver Histology and genes']
        s['A9']=' 00184.0 ';s['A10']='184/lesion'
        s['C9']=4.652;s['C10']=4.652  # Same value still must not deduplicate across samples.
        s['F8']='Gene A (fold change)';s['F9']=2;s['F10']=3
        out=io.BytesIO();w.save(out);raw=out.getvalue();uid=self.stage(raw)
        before=self.counts();r=masld.review(self.store,[uid],self.actor)
        self.assertEqual(self.counts(),before)
        held=[x for x in r['records'] if x['source_id_annotation']=='lesion']
        self.assertEqual(len(held),3)
        for row in held:
            self.assertEqual(row['mouse_id'],'')
            self.assertEqual(row['candidate_mouse_id'],'184')
            self.assertEqual(row['normalized_source_id'],'184')
            self.assertEqual(row['raw_id'],'184/lesion')
            self.assertEqual(row['source_id_cell'],'A10')
            self.assertEqual(row['status'],'review')
            self.assertIn('ANNOTATED_MOUSE_ID_REQUIRES_REVIEW',row['reasons'])
            self.assertEqual(row['sources'][0]['source_id_annotation'],'lesion')
        self.assertEqual(r['summary']['ready'],3)
        self.assertEqual(r['summary']['conflict'],0)
        self.assertNotIn('C10',next(x for x in r['coverage'] if x['sheet']==s.title)['unmapped_numeric_cells'])
        result=masld.commit(self.store,[uid],self.actor,r['review_token'],'Only unannotated observations',True)
        self.assertEqual(result['measurements'],3)
        with self.store.db() as c:
            self.assertEqual({row[0] for row in c.execute('SELECT source_row FROM measurements')},{9})
            self.assertEqual(c.execute('SELECT original FROM uploads WHERE id=?',(uid,)).fetchone()[0],raw)
        repeated=masld.review(self.store,[self.stage(raw)],self.actor)
        self.assertEqual(repeated['summary']['duplicate'],3)
        self.assertEqual(repeated['summary']['review'],3)

    def test_confirmed_tumor_note_normalizes_mouse_and_preserves_provenance(self):
        w=openpyxl.load_workbook(io.BytesIO(workbook()));s=w['Liver Histology and genes']
        s['A9']=' 00184 / Tumor ';s['A10']='185 (tumour)'
        out=io.BytesIO();w.save(out);uid=self.stage(out.getvalue());r=masld.review(self.store,[uid],self.actor)
        self.assertEqual(r['summary']['ready'],3);self.assertEqual(r['summary']['missing'],1)
        for row in r['records']:
            self.assertIn(row['mouse_id'],('184','185'))
            self.assertEqual(row['candidate_mouse_id'],row['mouse_id'])
            self.assertIn(row['mouse_condition_note'],('Tumor','tumour'))
            self.assertEqual(row['sources'][0]['mouse_condition_note'],row['mouse_condition_note'])
        masld.commit(self.store,[uid],self.actor,r['review_token'],'User confirmed tumor is a mouse condition',True)
        import json
        with self.store.db() as c:
            mapping=json.loads(c.execute('SELECT mapping FROM uploads WHERE id=?',(uid,)).fetchone()[0])
            self.assertEqual(len(mapping['provenance']),4)
            self.assertTrue(all(v['sources'][0]['mouse_condition_note'] for v in mapping['provenance'].values()))
            self.assertEqual({v[0] for v in c.execute('SELECT mouse_id FROM measurements')},{'184','185'})
        uid=self.stage(out.getvalue());r=masld.review(self.store,[uid],self.actor)
        self.assertEqual(r['summary']['duplicate'],4)
        s['C9']=99;out=io.BytesIO();w.save(out)
        r=masld.review(self.store,[self.stage(out.getvalue())],self.actor)
        self.assertEqual(r['summary']['conflict'],1);self.assertEqual(r['summary']['saveable'],0)

    def test_histology_unresolved_ids_and_id_annotations_remain_visible(self):
        w=openpyxl.load_workbook(io.BytesIO(workbook()));s=w['Liver Histology and genes']
        labels=['184 / lesion','185 (sample)','184/185',None,'unknown','=184','999/tumor',True,'184.5']
        for n,label in enumerate(labels,9):
            s.cell(n,1).value=label;s.cell(n,3,1);s.cell(n,4,0)
        s.cell(18,1,'185');s.cell(18,3,2);s.cell(18,4,0)
        s['A18'].font=openpyxl.styles.Font(color='FFFF0000')
        out=io.BytesIO();w.save(out);r=masld.review(self.store,[self.stage(out.getvalue())],self.actor)
        self.assertEqual(r['summary']['total'],20)
        self.assertEqual(r['summary']['saveable'],0)
        for row in r['records']:
            self.assertEqual(row['status'],'review')
            if row['source_id_cell'] in ('A11','A12','A13','A14','A16','A17'):
                self.assertEqual(row['candidate_mouse_id'],'')
            if row['source_id_cell']=='A14':self.assertIn('SOURCE_ID_FORMULA_REQUIRES_REVIEW',row['reasons'])
            if row['source_id_cell']=='A18':self.assertIn('SOURCE_ID_COLOR_ANNOTATION',row['reasons'])
            if row['source_id_cell']=='A15':
                self.assertEqual(row['normalized_source_id'],'999');self.assertEqual(row['candidate_mouse_id'],'')
        with self.store.db() as c:c.execute("UPDATE mice SET experiment='Exp3' WHERE mouse_id='184'")
        r=masld.review(self.store,[self.stage(out.getvalue())],self.actor)
        self.assertTrue(all(x['candidate_mouse_id']=='' for x in r['records'] if x['normalized_source_id']=='184'))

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

    def test_side_by_side_glucose_tables_keep_their_own_ids_and_weights(self):
        w=openpyxl.load_workbook(io.BytesIO(workbook()));s=w['Metabolic Biochemical outcomes']
        s['A12']='ITT';s['H12']='oGTT'
        for col,value in {1:'ID',2:'Bodyweight',3:0,4:15,8:'ID',9:'Bodyweight',10:0,11:15}.items():s.cell(13,col,value)
        for col,value in {1:184,2:25,3:8,4:7,8:185,9:29,10:8,11:12}.items():s.cell(14,col,value)
        out=io.BytesIO();w.save(out);r=masld.review(self.store,[self.stage(out.getvalue())],self.actor)
        rows=[x for x in r['records'] if x['source_sheet']==s.title]
        self.assertEqual(len(rows),6);self.assertEqual(r['summary']['conflict'],0)
        self.assertEqual({(x['mouse_id'],x['metric'],x['value']) for x in rows if x['timepoint']=='0 min'},{('184','ITT',8),('185','oGTT',8)})
        self.assertEqual({x['timepoint'] for x in rows if x['metric']=='Body weight'},{'ITT test day','oGTT test day'})
        self.assertTrue(all(x['status']=='review' for x in rows))  # No guessed units.

    def test_neutrophil_exclusion_requires_legend_and_checks_entire_row(self):
        w=openpyxl.load_workbook(io.BytesIO(workbook()));s=w['Neutrophil panels']
        s['B2']='Granulopoiesis Panel for liver';s['L2']='All tumour mice excluded and highlighted in red'
        s['D7']='%Neu in singlet';s['E7']='#Neu count'
        for row,mid in ((8,184),(9,185)):
            s.cell(row,3,f'Liver_{mid}.fcs');s.cell(row,4,5);s.cell(row,5,20)
        s['C9'].font=openpyxl.styles.Font(color='FFFF0000')
        out=io.BytesIO();w.save(out);r=masld.review(self.store,[self.stage(out.getvalue())],self.actor)
        rows=[x for x in r['records'] if x['source_sheet']==s.title]
        self.assertEqual(sum(x['status']=='ready' for x in rows),2)
        self.assertTrue(all('SOURCE_EXCLUDED_TUMOUR_ROW' in x['reasons'] for x in rows if x['mouse_id']=='185'))
        s['L2']=None;out=io.BytesIO();w.save(out);r=masld.review(self.store,[self.stage(out.getvalue())],self.actor)
        self.assertTrue(all('PANEL_EXCLUSION_ANNOTATIONS_REQUIRE_REVIEW' in x['reasons'] for x in r['records'] if x['source_sheet']==s.title))

    def test_misfiled_exact_copy_is_duplicate_but_changed_value_is_conflict(self):
        def gut(value):
            w=openpyxl.load_workbook(io.BytesIO(workbook()));s=w['FACS panels Gut']
            s.append([None,'Frequency','Cells/DC | Freq. of Parent']);s.append([None,184,value])
            out=io.BytesIO();w.save(out);return out.getvalue()
        uid=self.stage(gut(5));r=masld.review(self.store,[uid],self.actor);masld.commit(self.store,[uid],self.actor,r['review_token'],'test',True)
        uid=self.stage(gut(5),'Exp 5.xlsx');r=masld.review(self.store,[uid],self.actor)
        row=next(x for x in r['records'] if x['source_sheet']=='FACS panels Gut')
        self.assertEqual(row['status'],'duplicate');self.assertIn('IDENTICAL_CROSS_EXPERIMENT_COPY',row['reasons'])
        uid=self.stage(gut(6),'Exp 5.xlsx');r=masld.review(self.store,[uid],self.actor)
        row=next(x for x in r['records'] if x['source_sheet']=='FACS panels Gut')
        self.assertEqual(row['status'],'conflict')

    def test_relative_weight_change_is_not_bounded_as_a_fraction(self):
        w=openpyxl.load_workbook(io.BytesIO(workbook()));s=w['Available Material for future']
        s.append([184,'HH1-00184',0]);s.append([185,'HH1-00185',1])
        s=w['Metabolic Biochemical outcomes'];s['B16']='ID';s['C16']='Lab-ID';s['E16']='weight gain (%)'
        s['B17']='HH1-00184';s['E17']=111.6;s['B18']='HH1-00185';s['E18']=-5
        out=io.BytesIO();w.save(out);r=masld.review(self.store,[self.stage(out.getvalue())],self.actor)
        rows=[x for x in r['records'] if x['metric']=='Body weight gain']
        self.assertEqual(len(rows),2)
        for row in rows:
            self.assertEqual(row['status'],'review')
            self.assertEqual(row['reasons'],['DERIVED_ENDPOINT_REQUIRES_REVIEW'])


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

    def test_background_preview_routes_owner_csrf_and_unchanged_data(self):
        import http.client,json,threading,time
        from scripts.app.server import make_server
        server=make_server('127.0.0.1',0,self.store.path);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        token,user=self.store.login('reviewer','testing-password-123')
        def request(path,body=None,csrf=None,cookie=None):
            conn=http.client.HTTPConnection('127.0.0.1',server.server_port)
            conn.request('GET' if body is None else 'POST',path,None if body is None else json.dumps(body),{'Content-Type':'application/json','Cookie':'lab_session='+(cookie or token),'X-CSRF-Token':user['csrf'] if csrf is None else csrf})
            response=conn.getresponse();result=response.status,json.loads(response.read());conn.close();return result
        try:
            _,upload=request('/api/upload',{'filename':'Exp 2.xlsx','kind':'masld','content':base64.b64encode(workbook()).decode()})
            body={'upload_ids':[upload['upload_id']]}
            self.assertEqual(request('/api/masld/review-jobs',body,csrf='bad')[0],403)
            before=self.store.snapshot()
            status,job=request('/api/masld/review-jobs',body);self.assertEqual(status,202)
            url='/api/masld/review-jobs/'+job['job_id']
            other=self.store.create_user('other','another-password-123',actor=self.actor)['id'];other_token,_=self.store.login('other','another-password-123')
            self.assertEqual(request(url,cookie=other_token)[0],404)
            self.assertEqual(request(url+'/result',cookie=other_token)[0],404)
            for _ in range(100):
                _,state=request(url)
                if state['status']!='running':break
                time.sleep(.02)
            self.assertEqual(state['status'],'done')
            status,report=request(url+'/result');self.assertEqual(status,200);self.assertEqual(report['summary']['saveable'],4)
            after=self.store.snapshot()
            for table in ('mice','metrics','measurements'):self.assertEqual(before[table],after[table])
            server.masld_jobs.ttl=-1;self.assertEqual(request(url)[0],410)
        finally:server.shutdown();server.server_close();thread.join()


class MasldJobTests(unittest.TestCase):
    setUp=MasldTests.setUp
    tearDown=MasldTests.tearDown
    def test_running_preview_is_bounded_and_failure_releases_slot(self):
        import threading,time
        from unittest.mock import patch
        from scripts.imports.masld_jobs import ReviewJobs
        uid=self.store.stage('Exp 2.xlsx',base64.b64encode(workbook()).decode(),self.actor,kind='masld')['upload_id']
        slot=threading.BoundedSemaphore(1);jobs=ReviewJobs(self.store,slot);started=threading.Event();release=threading.Event()
        def fail(*args):started.set();release.wait(3);raise Problem('Source changed',409)
        with patch('scripts.imports.masld_jobs.review',side_effect=fail):
            job=jobs.start([uid],self.actor);self.assertTrue(started.wait(1))
            with self.assertRaises(Problem):jobs.start([uid],self.actor)
            release.set()
            for _ in range(100):
                status=jobs.status(job['job_id'],self.actor)
                if status['status']=='failed':break
                time.sleep(.02)
            self.assertEqual(status['error_status'],409)
            for _ in range(100):
                if slot.acquire(blocking=False):slot.release();break
                time.sleep(.02)
            else:self.fail('Preview did not release import slot')
        jobs.close()
