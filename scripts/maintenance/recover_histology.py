"""Recover only absent numeric Sheet1 histology; immutable upload and audited inserts.

Dry run by default. Never replaces existing values or creates mouse/metric definitions.
The confirmed source hash/Sheet1 definition comes from the project's original import.
"""
import argparse
import hashlib
import json
import re
import secrets
from pathlib import Path
from scripts.app.service import Store, Problem, dump, metric_identity, number

CONFIRMED_SHA256 = '022f8c6047d10bcaa322649f261db6eccb74faceed87b8264084fd5f387314f2'


def plan(store, c, uid):
    upload=c.execute('SELECT * FROM uploads WHERE id=?',(uid,)).fetchone()
    if not upload:raise Problem('Source upload not found.')
    if upload['sha256']!=CONFIRMED_SHA256 or hashlib.sha256(upload['original']).hexdigest()!=CONFIRMED_SHA256:
        raise Problem('This is not the previously confirmed Histology source.')
    table=store.read_table(upload['filename'],upload['original'],'Sheet1')
    if not table.get('histology_source_cells'):raise Problem('Expected the normalized side-by-side Histology table.')
    mice={m['mouse_id']:dict(m) for m in c.execute('SELECT * FROM mice')}
    metrics={}
    for name in ('PSR','HE'):
        meta=dict(name=name,unit='%',organ='Liver',gate='',parent_gate='',denominator='')
        metric=c.execute('SELECT id FROM metrics WHERE identity=?',(metric_identity(meta,{}),)).fetchone()
        if not metric:raise Problem('Expected the existing Liver '+name+' (%) metric.')
        metrics[name]=metric['id']
    result={'new':[],'duplicates':[],'conflicts':[],'missing':[]}
    for values,source in zip(table['rows'],table['histology_source_cells'],strict=True):
        row=dict(zip(table['headers'],values));mid=row['Mouse number']
        if mid not in mice:raise Problem('Source mouse is not in the roster: '+mid)
        normalize_exp=lambda value:re.sub(r'\s+','',value).casefold()
        if normalize_exp(row['Experiment'])!=normalize_exp(mice[mid]['experiment']):
            raise Problem('Experiment mismatch for mouse '+mid)
        for name,metric_id in metrics.items():
            entry=dict(mouse_id=mid,metric_id=metric_id,metric=name,source_sheet='Sheet1',source_cell=source[name],
                       source_row=source['row'],value=number(row[name],'Source blank' if row[name]=='' else '', '%'))
            old=c.execute("SELECT id,value FROM measurements WHERE mouse_id=? AND metric_id=? AND timepoint='endpoint' AND replicate='1'",(mid,metric_id)).fetchone()
            if entry['value'] is None:status='missing'
            elif old:status='duplicates' if old['value']==entry['value'] else 'conflicts'
            else:status='new'
            if old:entry.update(existing_id=old['id'],existing_value=old['value'])
            result[status].append(entry)
    return result,upload


def recover(store, uid, expected_new, reason):
    """Revalidate under the write lock; one transaction, all conflicts abort."""
    with store.db() as c:
        c.execute('BEGIN IMMEDIATE')
        result,upload=plan(store,c,uid)
        if result['conflicts']:raise Problem('Existing values conflict with Sheet1; nothing was saved.')
        if len(result['new'])!=expected_new:raise Problem('The number of absent numeric values changed; review again.')
        if not result['new']:return {'measurements':0,'skipped':len(result['duplicates'])}
        if upload['status']!='pending':raise Problem('Expected a pending immutable source upload.')
        actor=upload['owner'];user=c.execute('SELECT role FROM users WHERE id=?',(actor,)).fetchone()
        if not user or user['role'] not in ('admin','editor') or store.access_disabled(c,actor):raise Problem('The source owner cannot import data.')
        # Preservation is checked before COMMIT so a violation rolls back inserts.
        def fingerprint(query):return hashlib.sha256(dump([list(r) for r in c.execute(query)]).encode()).hexdigest()
        max_id=c.execute('SELECT coalesce(max(id),0) FROM measurements').fetchone()[0]
        preserved={t:fingerprint('SELECT * FROM '+t+' ORDER BY '+key) for t,key in [('mice','mouse_id'),('metrics','id'),('users','id')]}
        old_measurements=fingerprint('SELECT * FROM measurements ORDER BY id')
        provenance={}
        for entry in result['new']:
            rid=c.execute("INSERT INTO measurements(mouse_id,metric_id,timepoint,replicate,value,missing_reason,upload_id,source_row) VALUES(?,?,'endpoint','1',?,'',?,?)",(entry['mouse_id'],entry['metric_id'],entry['value'],uid,entry['source_row'])).lastrowid
            source={**entry,'upload_id':uid,'sha256':upload['sha256']}
            provenance[str(rid)]=source
            c.execute('INSERT OR IGNORE INTO upload_mice VALUES(?,?)',(uid,entry['mouse_id']))
            store.event(c,actor,'create','measurement',rid,None,{**entry,'timepoint':'endpoint','replicate':'1','sources':[source]},reason)
        mapping={'kind':'histology-recovery','sheet':'Sheet1','organ':'Liver','unit':'%', 'provenance':provenance,
                 'duplicates_skipped':len(result['duplicates']),'blank_source_cells_held':result['missing']}
        c.execute("UPDATE uploads SET status='committed',mapping=? WHERE id=?",(dump(mapping),uid))
        store.event(c,actor,'import','upload',uid,None,{'measurements':len(provenance),'sha256':upload['sha256'],'mapping':mapping},reason)
        for t,key in [('mice','mouse_id'),('metrics','id'),('users','id')]:
            if fingerprint('SELECT * FROM '+t+' ORDER BY '+key)!=preserved[t]:raise Problem('Preservation check failed: '+t)
        if fingerprint(f'SELECT * FROM measurements WHERE id<={max_id} ORDER BY id')!=old_measurements:raise Problem('Existing measurements changed.')
        return {'measurements':len(provenance),'skipped':len(result['duplicates']),'source_blanks_held':len(result['missing'])}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--db',required=True);p.add_argument('--upload-id',required=True)
    p.add_argument('--apply',action='store_true');p.add_argument('--expected-new',type=int);p.add_argument('--reason')
    args=p.parse_args()
    if args.apply and (args.expected_new is None or not args.reason):p.error('--apply requires --expected-new and --reason')
    # Do not run Store migrations or create a missing database during recovery.
    store=object.__new__(Store);store.path=Path(args.db).resolve().as_uri()+('?mode=rw' if args.apply else '?mode=ro')
    store.existing_only=True;store.import_review_secret=secrets.token_bytes(32)
    with store.db() as c:
        c.execute('BEGIN');result,_=plan(store,c,args.upload_id)
        print(json.dumps({'counts':{k:len(v) for k,v in result.items()},'new':result['new'],'conflicts':result['conflicts'],'missing':result['missing']},ensure_ascii=False))
    if args.apply:print(json.dumps(recover(store,args.upload_id,args.expected_new,args.reason)))

if __name__=='__main__':main()
