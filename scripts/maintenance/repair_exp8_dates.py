"""Apply the source-owner-confirmed Exp8 year correction. Dry run by default."""
import argparse,hashlib,io,json,re,secrets
from pathlib import Path
import openpyxl
from scripts.app.service import Store,Problem,dump,metric_identity
from scripts.imports.polish_masld import extract,EXP8_CONFIRMED_SHA256,EXP8_DATE_CORRECTIONS


def plan(store,c,uid):
    u=c.execute('SELECT * FROM uploads WHERE id=?',(uid,)).fetchone()
    if not u or u['filename']!='Exp 8.xlsx' or u['sha256']!=EXP8_CONFIRMED_SHA256 or hashlib.sha256(u['original']).hexdigest()!=EXP8_CONFIRMED_SHA256:
        raise Problem('The confirmed immutable Exp8 source is required.')
    roster={r['mouse_id']:dict(r) for r in c.execute('SELECT * FROM mice')}
    book=openpyxl.load_workbook(io.BytesIO(u['original']));cached=openpyxl.load_workbook(io.BytesIO(u['original']),data_only=True)
    try:data=extract({u['filename']:book},{u['filename']:cached},roster,[{'file':u['filename'],'sha256':u['sha256']}],archive_cells=False)
    finally:book.close();cached.close()
    meta=dict(name='Body weight',unit='g',organ='',gate='',parent_gate='',denominator='')
    metric=c.execute('SELECT id FROM metrics WHERE identity=?',(metric_identity(meta,{}),)).fetchone()
    if not metric:raise Problem('Existing Body weight (g) metric required.')
    mapping=json.loads(u['mapping'] or '{}');provenance=mapping.get('provenance',{})
    report={k:[] for k in ('move','new','duplicate','held','conflict')}
    for r in data['measurements']:
        if r.get('source_header_cell') not in EXP8_DATE_CORRECTIONS or r['source_sheet']!='Metabolic Biochemical outcomes':continue
        correction=r.get('date_correction')
        if not correction:raise Problem('Expected the confirmed date correction.')
        e={k:r[k] for k in ('mouse_id','value','source_cell','source_header_cell','source_sheet','record_id','date_correction','raw_value','raw_id','source_header','source_format','source_formula','scale_factor')}
        e.update(metric_id=metric['id'],timepoint=r['timepoint'],replicate='1',source_row=int(re.search(r'\d+$',r['source_cell'])[0]),upload_id=uid,sha256=u['sha256'])
        if r['status']!='ready' or r['value'] is None:
            report['held'].append({**e,'reason':r['review_reason'] or r['missing_reason']});continue
        olddate=correction['original_date'][:10]
        old=c.execute('SELECT * FROM measurements WHERE mouse_id=? AND metric_id=? AND timepoint=? AND replicate=?',(r['mouse_id'],metric['id'],olddate,'1')).fetchone()
        target=c.execute('SELECT * FROM measurements WHERE mouse_id=? AND metric_id=? AND timepoint=? AND replicate=?',(r['mouse_id'],metric['id'],r['timepoint'],'1')).fetchone()
        def matches(row):
            sources=provenance.get(str(row['id']),{}).get('sources',[])
            return (row['upload_id']==uid and row['value']==r['value'] and row['missing_reason']=='' and row['source_row']==e['source_row']
                    and any(s.get('source_cell')==r['source_cell'] and s.get('source_sheet')==r['source_sheet'] for s in sources))
        if old:
            e['before']=dict(old)
            if target or old['version']!=1 or not matches(old):report['conflict'].append(e)
            else:report['move'].append(e)
        elif target:
            if matches(target):report['duplicate'].append(e)
            else:report['conflict'].append(e)
        else:report['new'].append(e)
    if not any(report.values()):raise Problem('No confirmed source cells were found.')
    return report,u


def apply(store,uid,expected_move,expected_new,reason):
    with store.db() as c:
        c.execute('BEGIN IMMEDIATE');report,u=plan(store,c,uid)
        if report['conflict']:raise Problem('Conflicting or manually changed observations; nothing saved.')
        if (len(report['move']),len(report['new']))!=(expected_move,expected_new):raise Problem('Counts changed; review again.')
        if not report['move'] and not report['new']:return {'moved':0,'added':0}
        actor=u['owner'];user=c.execute('SELECT role FROM users WHERE id=?',(actor,)).fetchone()
        if not user or user['role'] not in ('editor','admin') or store.access_disabled(c,actor):raise Problem('Source owner cannot edit data.')
        def fingerprint(query,args=()):return hashlib.sha256(dump([[{'blob_sha256':hashlib.sha256(v).hexdigest(),'bytes':len(v)} if isinstance(v,bytes) else v for v in r] for r in c.execute(query,args)]).encode()).hexdigest()
        preserved={t:fingerprint('SELECT * FROM '+t+' ORDER BY '+key) for t,key in [('mice','mouse_id'),('metrics','id'),('users','id')]}
        old_rows={r['id']:dict(r) for r in c.execute('SELECT * FROM measurements')}
        other_uploads=fingerprint('SELECT * FROM uploads WHERE id!=? ORDER BY id',(uid,))
        mapping=json.loads(u['mapping'] or '{}');provenance=mapping.setdefault('provenance',{})
        resolved=[]
        for action in ('move','new'):
            for e in report[action]:
                source={k:v for k,v in e.items() if k!='before'}
                if action=='move':
                    before=e['before'];rid=before['id']
                    c.execute('UPDATE measurements SET timepoint=?,version=version+1 WHERE id=?',(e['timepoint'],rid))
                    for p in provenance[str(rid)]['sources']:
                        if p.get('source_cell')==e['source_cell'] and p.get('source_sheet')==e['source_sheet']:p['date_correction']=e['date_correction']
                else:
                    before=None
                    rid=c.execute("INSERT INTO measurements(mouse_id,metric_id,timepoint,replicate,value,missing_reason,upload_id,source_row) VALUES(?,?,?,'1',?,'',?,?)",(e['mouse_id'],e['metric_id'],e['timepoint'],e['value'],uid,e['source_row'])).lastrowid
                    provenance[str(rid)]={'record_id':e['record_id'],'sources':[source]}
                    c.execute('INSERT OR IGNORE INTO upload_mice VALUES(?,?)',(uid,e['mouse_id']))
                after=dict(c.execute('SELECT * FROM measurements WHERE id=?',(rid,)).fetchone())
                store.event(c,actor,'update' if before else 'create','measurement',rid,before,{**after,'sources':[source]},reason)
                resolved.append({'id':rid,'source_cell':e['source_cell'],'source_sheet':e['source_sheet'],'date_correction':e['date_correction']})
        for held in mapping.get('held',[]):
            if any(held.get('source_cell')==r['source_cell'] and held.get('source_sheet')==r['source_sheet'] for r in resolved):held['resolution']='Resolved by source-owner-confirmed Exp8 year correction; original review retained'
        mapping.setdefault('date_correction_history',[]).append({'reason':reason,'moved':len(report['move']),'added':len(report['new']),'resolved':resolved})
        c.execute('UPDATE uploads SET mapping=? WHERE id=?',(dump(mapping),uid))
        store.event(c,actor,'update','upload',uid,{'sha256':u['sha256']},{'sha256':u['sha256'],'moved':len(report['move']),'added':len(report['new']),'correction':'Exp8 yearless dates after 2026 marker'},reason)
        changes={e['before']['id']:e['timepoint'] for e in report['move']}
        for row in c.execute('SELECT * FROM measurements'):
            if row['id'] in old_rows:
                expected=old_rows[row['id']].copy()
                if row['id'] in changes:expected.update(timepoint=changes[row['id']],version=expected['version']+1)
                if dict(row)!=expected:raise Problem('Existing measurement preservation failed.')
        for t,key in [('mice','mouse_id'),('metrics','id'),('users','id')]:
            if fingerprint('SELECT * FROM '+t+' ORDER BY '+key)!=preserved[t]:raise Problem('Preservation failed: '+t)
        if fingerprint('SELECT * FROM uploads WHERE id!=? ORDER BY id',(uid,))!=other_uploads:raise Problem('Other uploads changed.')
        if c.execute('SELECT original FROM uploads WHERE id=?',(uid,)).fetchone()[0]!=u['original']:raise Problem('Source bytes changed.')
        return {'moved':len(report['move']),'added':len(report['new']),'held':len(report['held'])}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--db',required=True);p.add_argument('--upload-id',required=True)
    p.add_argument('--apply',action='store_true');p.add_argument('--expected-move',type=int);p.add_argument('--expected-new',type=int);p.add_argument('--reason')
    a=p.parse_args()
    if a.apply and (a.expected_move is None or a.expected_new is None or not a.reason):p.error('Apply requires expected counts and reason.')
    store=object.__new__(Store);store.path=Path(a.db).resolve().as_uri()+('?mode=rw' if a.apply else '?mode=ro');store.existing_only=True;store.import_review_secret=secrets.token_bytes(32)
    with store.db() as c:
        c.execute('BEGIN');report,_=plan(store,c,a.upload_id);print(json.dumps({'counts':{k:len(v) for k,v in report.items()},'conflicts':report['conflict']},ensure_ascii=False))
    if a.apply:print(json.dumps(apply(store,a.upload_id,a.expected_move,a.expected_new,a.reason)))

if __name__=='__main__':main()
