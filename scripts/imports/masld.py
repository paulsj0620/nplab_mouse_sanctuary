"""MASLD batch review and append-only commit. Extraction never writes research data."""
import collections
import gc
import hashlib
import hmac
import io
import json
import re
import secrets
import zipfile
import xml.etree.ElementTree as ET

import openpyxl
from scripts.app.service import Problem, clean, dump, metric_identity, number, required
from scripts.imports.polish_masld import extract, experiment

VERSION = 'masld-3'
MAX_FILES = 10
MAX_OBSERVATIONS = 100000


def load_book(filename, raw, data_only=False):
    if not experiment(filename):
        raise Problem('Use an experiment filename such as Exp 9.xlsx.')
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            if sum(i.file_size for i in z.infolist()) > 60*1024*1024:
                raise Problem('The uncompressed workbook exceeds 60 MB.',413)
            sheets=[n for n in z.namelist() if re.fullmatch(r'xl/worksheets/sheet\d+\.xml',n)]
            if not 1 <= len(sheets) <= 30:raise Problem('A workbook must contain 1–30 sheets.')
            count=0
            for name in sheets:
                # Check actual coordinates before openpyxl allocates cells; dimensions can be misleading.
                for _,node in ET.iterparse(io.BytesIO(z.read(name)),events=('end',)):
                    if node.tag.endswith('}c'):
                        col,row=openpyxl.utils.cell.coordinate_from_string(node.attrib['r'])
                        if row>10001 or openpyxl.utils.column_index_from_string(col)>200:
                            raise Problem('The limit is 10,000 rows and 200 columns per sheet.')
                        count+=1
                        if count>300000:raise Problem('The workbook contains too many cells.',413)
                    node.clear()
        w=openpyxl.load_workbook(io.BytesIO(raw),data_only=data_only,keep_links=False)
        if 'Description - Experiment' not in w or not any(s in w for s in ('Metabolic Biochemical outcomes','Liver Histology and genes','FACS panels Liver')):
            w.close();raise Problem('This is not a supported MASLD experiment workbook.')
        if any(s.max_row>10001 or s.max_column>200 for s in w):
            w.close();raise Problem('The limit is 10,000 rows and 200 columns per sheet.')
        return w
    except Problem:raise
    except Exception as e:raise Problem('Could not read the MASLD workbook. Check that it is a valid XLSX file.') from e


def describe(filename,raw):
    w=load_book(filename,raw)
    try:return {'kind':'masld','sheets':w.sheetnames,'sheet':'','headers':[],'rows':[]}
    finally:
        w.close();w=None;gc.collect()


def formula_cache(raw,book):
    """Only formula cells need cached values; don't duplicate every styled cell."""
    cache=openpyxl.Workbook();cache.remove(cache.active)
    wanted={}
    for sheet in book:
        cache.create_sheet(sheet.title)
        cells={c.coordinate for row in sheet for c in row if c.data_type=='f'}
        if cells:wanted[sheet.title]=cells
    if wanted:
        reader=openpyxl.load_workbook(io.BytesIO(raw),read_only=True,data_only=True,keep_links=False)
        try:
            for name,coordinates in wanted.items():
                for row in reader[name]:
                    for cell in row:
                        if getattr(cell,'coordinate',None) in coordinates:cache[name][cell.coordinate]=cell.value
        finally:reader.close()
    return cache


def authorize(store,c,actor):
    user=c.execute('SELECT role FROM users WHERE id=?',(actor,)).fetchone()
    if not user or user['role'] not in ('admin','editor') or store.access_disabled(c,actor):
        raise Problem('Import access is not allowed.',403)


def get_uploads(store,c,ids,actor):
    authorize(store,c,actor)
    if not isinstance(ids,list) or not 1<=len(ids)<=MAX_FILES or any(not isinstance(i,str) for i in ids) or len(set(ids))!=len(ids):
        raise Problem('Select 1–10 distinct experiment workbooks.')
    uploads=[]
    for uid in ids:
        u=c.execute('SELECT * FROM uploads WHERE id=? AND owner=?',(uid,actor)).fetchone()
        if not u:raise Problem('Your upload was not found.',404)
        if u['status']!='pending':raise Problem('A selected file has already been imported. Upload it again to review remaining items.',409)
        uploads.append(u)
    if len({experiment(u['filename']) for u in uploads})!=len(uploads):raise Problem('Select only one workbook version per experiment.')
    if sum(len(u['original']) for u in uploads)>20*1024*1024:raise Problem('The batch exceeds 20 MB.',413)
    return sorted(uploads,key=lambda u:experiment(u['filename']))


def prepare(store,c,ids,actor):
    uploads=get_uploads(store,c,ids,actor)
    roster={r['mouse_id']:dict(r) for r in c.execute('SELECT * FROM mice')}
    if not roster:raise Problem('Register the mouse roster in META Data before importing experiment workbooks.')
    books={};cached={}
    try:
        for u in uploads:
            books[u['filename']]=load_book(u['filename'],u['original'])
            cached[u['filename']]=formula_cache(u['original'],books[u['filename']])
        sources=[dict(file=u['filename'],sha256=u['sha256'],bytes=len(u['original']),upload_id=u['id']) for u in uploads]
        data=extract(books,cached,roster,sources,archive_cells=False)
    finally:
        for w in [*books.values(),*cached.values()]:w.close()
        books.clear();cached.clear()
        # Worksheet objects contain cycles. Release them before building/signing
        # the potentially large review in a memory-limited hosted process.
        w=None
        gc.collect()
    if len(data['measurements'])>MAX_OBSERVATIONS:raise Problem('The batch exceeds 100,000 observations.',413)
    defs={m['metric_id']:m for m in data['metrics']}
    existing_metrics={m['identity']:m['id'] for m in c.execute('SELECT id,identity FROM metrics')}
    existing={(r['mouse_id'],r['metric_id'],r['timepoint'],r['replicate']):dict(r) for r in c.execute('SELECT id,mouse_id,metric_id,timepoint,replicate,value,missing_reason,version FROM measurements')}
    by_record=collections.defaultdict(list)
    for p in data['provenance']:by_record[p['record_id']].append(p)
    records=[]
    for r in data['measurements']:
        d=defs[r['metric_id']]
        meta={k:clean(d.get(k)) for k in ('name','unit','organ','gate','parent_gate','denominator')}
        meta['parent_gate']=meta['gate'].rpartition('/')[0] or ('All events' if meta['gate'] else '')
        if meta['name'].startswith('MFI '):
            meta['name']=meta['name'][4:]
            meta['denominator']=meta['denominator'] or 'Not applicable (fluorescence intensity)'
        spec={**meta,'panel':d.get('panel',''),'column':r['source_header']}
        identity=metric_identity(meta,spec)
        reasons=[x for x in r['review_reason'].split('; ') if x]
        if r['mouse_id'] and re.sub(r'\s+','',roster[r['mouse_id']]['experiment'])!=experiment(r['source_file']):
            reasons.append('SOURCE_EXPERIMENT_MISMATCH')
        if not meta['unit']:reasons.append('UNIT_UNSPECIFIED')
        if meta['gate'] and not all(meta[k] for k in ('organ','parent_gate','denominator')):reasons.append('GATE_DEFINITION_INCOMPLETE')
        # Retain the project's confirmed MASLD Count definitions for the known panels.
        # An unrecognized panel still needs an explicit definition.
        if meta['name']=='Absolute Count' and d.get('panel') not in ('T Cell Panel','Treg Panel','Granulopoiesis Panel'):
            reasons.append('COUNT_UNIT_REQUIRES_REVIEW')
        # A relative change can exceed 100% or be negative. The separate derived
        # endpoint review still prevents importing an unverified calculation.
        validation_unit='' if meta['name']=='Body weight gain' else meta['unit']
        try:number(r['value'],r['missing_reason'] if r['value'] is None else '',validation_unit)
        except Problem:reasons.append('INVALID_VALUE')
        status='review' if reasons else ('missing' if r['value'] is None else 'ready')
        dbkey=(r['mouse_id'],existing_metrics.get(identity),r['timepoint'],r['replicate'])
        old=existing.get(dbkey)
        if 'CONFLICTING_OBSERVATIONS' in reasons:status='conflict'
        if old:
            same=old['value']==r['value'] and (r['value'] is not None or old['missing_reason']==r['missing_reason'])
            if not same:status='conflict';reasons.append('DATABASE_VALUE_CONFLICT')
            elif not reasons:status='duplicate'
            elif set(reasons)=={'SOURCE_EXPERIMENT_MISMATCH'}:
                # A misplaced copy of an already stored, fully identified value
                # requires no insert or reassignment of the authoritative mouse.
                status='duplicate';reasons.append('IDENTICAL_CROSS_EXPERIMENT_COPY')
        records.append({**r,'metric':meta['name'],'category':d['category'],'unit':meta['unit'],'organ':meta['organ'],'panel':d.get('panel',''),'gate':meta['gate'],'status':status,'reasons':sorted(set(reasons)),
                        'existing_value':old['value'] if old else None,'existing_id':old['id'] if old else None,
                        'existing_missing_reason':old['missing_reason'] if old else '',
                        'identity':identity,'meta':meta,'spec':spec,'sources':by_record[r['record_id']]})
    # Canonical identities can merge legacy aliases. Check again at the actual database key.
    groups=collections.defaultdict(list)
    for r in records:groups[(r['mouse_id'],r['identity'],r['timepoint'],r['replicate'])].append(r)
    for key,rs in groups.items():
        if not key[0] or len(rs)<2:continue
        if len({(r['value'],r['missing_reason']) for r in rs})>1:
            for r in rs:r['status']='conflict';r['reasons']=sorted(set(r['reasons']+['BATCH_VALUE_CONFLICT']))
        else:
            candidates=[r for r in rs if r['status'] in ('ready','missing')]
            for r in candidates[1:]:
                candidates[0]['sources'].extend(r['sources']);r['status']='duplicate';r['reasons'].append('IDENTICAL_BATCH_OBSERVATION')
    counts=dict(collections.Counter(r['status'] for r in records))
    for key in ('ready','missing','review','conflict','duplicate'):counts.setdefault(key,0)
    report={'version':VERSION,'summary':{**counts,'total':len(records),'saveable':counts['ready']+counts['missing'],'exact_duplicates_merged':data['summary']['exact_duplicates_merged'],'source_observations':data['summary']['source_observations'],'issues':len(data['review'])},
            'sources':sources,'coverage':data['coverage'],'issues':data['review'],'records':records}
    # Hash actual relevant state, not just an event counter. Rechecked under the commit write lock.
    revision=c.execute('SELECT coalesce(max(id),0) FROM events').fetchone()[0]
    signature=hmac.new(store.import_review_secret,digestmod=hashlib.sha256)
    for chunk in json.JSONEncoder(ensure_ascii=False,allow_nan=False).iterencode([VERSION,actor,revision,sources,list(roster.values()),records,data['review']]):
        signature.update(chunk.encode())
    report['review_token']=signature.hexdigest()
    return report,uploads


def public_report(report):
    # Return every row; the UI paginates locally and exports the full review.
    return {**report,'records':[{k:v for k,v in r.items() if k not in ('identity','meta','spec')} for r in report['records']]}


def review(store,ids,actor):
    with store.db() as c:
        c.execute('BEGIN')
        report,_=prepare(store,c,ids,actor)
    return public_report(report)


def commit(store,ids,actor,token,reason,acknowledge=False):
    reason=required(reason,'Import reason',2000)
    with store.db() as c:
        c.execute('BEGIN IMMEDIATE')
        report,uploads=prepare(store,c,ids,actor)
        if not isinstance(token,str) or not secrets.compare_digest(token,report['review_token']):
            raise Problem('The files or database changed. Run the preview again before saving.',409)
        if not report['summary']['saveable']:raise Problem('There are no new validated observations to save.',409)
        if (report['summary']['review'] or report['summary']['conflict'] or report['issues']) and acknowledge is not True:
            raise Problem('Review the held items and source coverage, then acknowledge the partial import.',409)
        upload_for={u['filename']:u['id'] for u in uploads}
        mappings={u['id']:{'kind':'masld','version':VERSION,'summary':report['summary'],'measurements':[],'provenance':{},'held':[],'coverage':[x for x in report['coverage'] if x['source_file']==u['filename']]} for u in uploads}
        added=0;metric_seen=collections.defaultdict(set)
        for r in report['records']:
            uid=upload_for[r['source_file']]
            if r['status'] not in ('ready','missing'):
                mappings[uid]['held'].append({'record_id':r['record_id'],'status':r['status'],'reasons':r['reasons'],'source_sheet':r['source_sheet'],'source_cell':r['source_cell']})
                continue
            meta=r['meta']
            c.execute('INSERT OR IGNORE INTO metrics(identity,name,unit,organ,gate,parent_gate,denominator) VALUES(?,?,?,?,?,?,?)',(r['identity'],*(meta[k] for k in ('name','unit','organ','gate','parent_gate','denominator'))))
            metric=c.execute('SELECT id FROM metrics WHERE identity=?',(r['identity'],)).fetchone()[0]
            row=int(re.search(r'\d+$',r['source_cell'])[0])
            rid=c.execute('INSERT INTO measurements(mouse_id,metric_id,timepoint,replicate,value,missing_reason,upload_id,source_row) VALUES(?,?,?,?,?,?,?,?)',(r['mouse_id'],metric,r['timepoint'],r['replicate'],r['value'],r['missing_reason'],uid,row)).lastrowid
            provenance=[{**p,'upload_id':upload_for[p['source_file']]} for p in r['sources']]
            # Use measurement ID: several sheets/cells may share the same source row number.
            mappings[uid]['provenance'][str(rid)]={'record_id':r['record_id'],'sources':provenance}
            if r['identity'] not in metric_seen[uid]:mappings[uid]['measurements'].append(r['spec']);metric_seen[uid].add(r['identity'])
            for p in provenance:c.execute('INSERT OR IGNORE INTO upload_mice VALUES(?,?)',(p['upload_id'],r['mouse_id']))
            store.event(c,actor,'create','measurement',rid,None,{'mouse_id':r['mouse_id'],'metric_id':metric,'timepoint':r['timepoint'],'replicate':r['replicate'],'value':r['value'],'missing_reason':r['missing_reason'],'sources':provenance},reason)
            added+=1
        for u in uploads:
            c.execute("UPDATE uploads SET status='committed',mapping=? WHERE id=?",(dump(mappings[u['id']]),u['id']))
            store.event(c,actor,'import','upload',u['id'],None,{'kind':'masld','sha256':u['sha256'],'batch_summary':report['summary'],'partial_import_acknowledged':acknowledge},reason)
    return {'measurements':added,'new_mice':0,'skipped':report['summary']['duplicate'],'held':report['summary']['review']+report['summary']['conflict']}
