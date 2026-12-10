"""Read-only MASLD extraction. Never opens a database or writes source workbooks.

The CLI uses Mouse-info as its roster and writes a JSON intermediate. The web
import supplies the current DB roster to extract(); ambiguous units, dates and
IDs remain review records.
"""
import argparse, collections, datetime as dt, hashlib, json, math, re
from pathlib import Path
import openpyxl


def text(v):
    return '' if v is None else str(v).strip()


def diet(v):
    s=text(v).lower()
    if '10:14' in s:return 'TRF 10:14'
    if '6:18' in s:return 'TRF 6:18'
    if 'reverse' in s or s=='rf':return 'Reverse'
    if 'alternate' in s or s=='adf':return 'ADF'
    if 'chow' in s or s in ('cd','ko','ko1','ko2'):return 'Chow'
    if 'western' in s or s in ('wd','wd1','wd2'):return 'Western'
    return text(v)


def digest(v):return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,default=str).encode()).hexdigest()[:16]


def experiment(filename):
    match=re.fullmatch(r'Exp\s*(\d+)\.xlsx', filename, re.I)
    return 'Exp'+str(int(match[1])) if match else ''


def red_annotation(cell):
    colors=[cell.fill.fgColor.index,cell.font.color.index if cell.font.color else None]
    return any(isinstance(v,str) and v.upper() in ('FFFF0000','00FF0000','FFFFC7CE') for v in colors)


def histology_id(raw):
    """Split source labels while retaining the annotation separately."""
    value=text(raw)
    if re.fullmatch(r'[0-9]+(?:\.0)?',value):
        return str(int(value.split('.')[0])), ''
    # Numeric/numeric labels (29/30) are ambiguous, not an annotated mouse 29.
    match=re.fullmatch(r'([0-9]+)\s*(?:/\s*([^/]+)|\(\s*([^()]+)\s*\))',value)
    if match:
        annotation=text(match[2] or match[3])
        if any(c.isalpha() for c in annotation):return str(int(match[1])),annotation
    return '', ''



# Source-owner confirmations, 2026-12-09: Exp4 P33 is 2025-07-01;
# Exp8 yearless tail belongs to 2026; Exp9 G4/H4 and L4 belong to 2025.
# Scope by immutable bytes, exact header cells and original values.
EXP4_CONFIRMED_SHA256 = 'e5c6aa5218027de7b7f3ebe5f2a1fae6545595163d0f69b7f21345b5709ba3ed'
EXP4_DATE_REASON = 'Source owner confirmed Exp4 P33 is 2025-07-01 (2026-12-09)'
EXP9_CONFIRMED_SHA256 = 'fe9cb56dcef76d0a96a6c74713a00def96afe12b662e3d0c00abde6226717784'
EXP9_DATE_REASON = 'Source owner confirmed Exp9 G4/H4 are 2025-10-20/2025-10-27 (2026-12-09)'
EXP9_L4_DATE_REASON = 'Source owner confirmed Exp9 L4 is 2025-11-24, followed by R4=2026-01-05 (2026-12-09)'
EXP9_DATE_CORRECTIONS = {'G4': (20.1, dt.datetime(2025,10,20)), 'H4': (27.1, dt.datetime(2025,10,27)),
                         'L4': (dt.datetime(2026,11,24), dt.datetime(2025,11,24))}
EXP8_DATE_REASON = 'Source owner confirmed yearless dates after the 2026 marker are 2026 (2026-12-09)'

EXP8_CONFIRMED_SHA256 = 'e12bae2b013606295b43206681dc095390d193483aaac7ed197036d2ef8c58fd'
EXP8_DATE_CORRECTIONS = dict(zip(
    ('Q43','R43','S43','T43','U43','E64','F64','G64'),
    ('01-19','01-26','02-02','02-09','02-16','02-23','03-02','03-09')))


def confirmed_weight_date(filename, sha256, sheet, cell):
    original=cell.value
    if (filename=='Exp 4.xlsx' and sha256==EXP4_CONFIRMED_SHA256
        and sheet=='Metabolic Biochemical outcomes' and cell.coordinate=='P33'
        and original==dt.datetime(1900,1,28,12)):
        return dt.datetime(2025,7,1)
    exp9=EXP9_DATE_CORRECTIONS.get(cell.coordinate)
    if (filename=='Exp 9.xlsx' and sha256==EXP9_CONFIRMED_SHA256
        and sheet=='Metabolic Biochemical outcomes' and exp9 and original==exp9[0]):
        return exp9[1]
    suffix=EXP8_DATE_CORRECTIONS.get(cell.coordinate)
    if (filename=='Exp 8.xlsx' and sha256==EXP8_CONFIRMED_SHA256
        and sheet=='Metabolic Biochemical outcomes' and suffix
        and isinstance(original,dt.datetime)
        and original.date().isoformat()=='2025-'+suffix):
        return original.replace(year=2026)
    return original


EXP8_GENE_REASON = 'Source owner confirmed Exp8 Ilb1 is Il1b (2026-12-10)'


def confirmed_gene_symbol(filename, sha256, sheet, cell):
    if (filename=='Exp 8.xlsx' and sha256==EXP8_CONFIRMED_SHA256
        and sheet=='Liver Histology and genes' and cell.coordinate=='N8' and cell.value=='Ilb1'):
        return {'original_symbol':'Ilb1','canonical_symbol':'Il1b','source_header_cell':'N8',
                'source_sha256':sha256,'reason':EXP8_GENE_REASON}
    return None


def extract(books, cached, roster, sources=None, archive_cells=True):
    """Extract in memory. Inputs are never saved; caller supplies the current roster."""
    source_hashes={entry['file']:entry.get('sha256','') for entry in (sources or [])}
    roster={str(k):{**v,'experiment':re.sub(r'\s+','',text(v.get('experiment')))} for k,v in roster.items()}
    aliases=collections.defaultdict(set);reviews=[];defs={};records=[];used=set();links=[]
    def issue(code,f,s,a,detail,mouse='',action='Confirm before import'):
        reviews.append(dict(issue_id='R'+str(len(reviews)+1).zfill(5),code=code,mouse_id=mouse,source_file=f,sheet=s,cell=a,detail=detail,action=action,resolution=''))
    expected=('Description - Experiment','Available Material for future','Metabolic Biochemical outcomes','Liver Histology and genes','FACS panels Liver','FACS panels Gut','Neutrophil panels')
    inventories=[]
    for f,w in books.items():
        if f=='Mouse-info.xlsx':continue
        for sn in expected:
            if sn not in w:
                issue('MISSING_SHEET',f,sn,'','Expected sheet is absent; nothing extracted from it.')
                w.create_sheet(sn);cached[f].create_sheet(sn)
        for s in w:
            cells=[c for row in s for c in row if c.value is not None]
            inventories.append(dict(source_file=f,sheet=s.title,nonempty_cells=len(cells),formula_cells=sum(c.data_type=='f' for c in cells)))
    # Only explicit Perakakis ID / Pyret rows establish cross-identifiers.
    alias_rows=[]
    for f,w in books.items():
        if 'Available Material for future' not in w:continue
        s=w['Available Material for future']
        for row in s:
            mid=row[0].value;pyret=text(row[1].value) if len(row)>1 else ''
            if isinstance(mid,(int,float)) and not isinstance(mid,bool) and float(mid).is_integer() and pyret.startswith('HH1-'):
                mid=str(int(mid))
                if mid in roster:
                    aliases[pyret].add(mid)
                    if roster[mid]['experiment']!=experiment(f):
                        issue('ROSTER_EXPERIMENT_MISMATCH',f,s.title,row[0].coordinate,
                              f'Mouse {mid}: roster {roster[mid]["experiment"]}; workbook {experiment(f)}. Alias is not reassigned.',mid,
                              'Confirm the experiment-specific ID mapping; never infer it from row order')
                    alias_rows.append(dict(mouse_id=mid,alias=pyret,earmark=row[2].value if len(row)>2 else None,source_file=f,source_sheet=s.title,source_cell=row[1].coordinate))
    for alias,ids in aliases.items():
        if len(ids)>1:issue('ALIAS_CONFLICT','','',alias,','.join(sorted(ids)))
    def resolve(raw,exp):
        s=text(raw)
        if s in aliases:
            ids={k for k in aliases[s] if roster[k]['experiment']==exp}
            return next(iter(ids)) if len(ids)==1 else None
        m=re.fullmatch(r'(?:Liver|Gut|Spleen)[_ -](\d+)(?:\.fcs)?',s,re.I)
        if not m:m=re.search(r'-(\d+)_Unmixed\.fcs$',s,re.I)
        if m:return m[1] if m[1] in roster and roster[m[1]]['experiment']==exp else None
        if re.fullmatch(r'\d+(?:\.0)?',s):
            k=str(int(float(s)))
            if k in roster and roster[k]['experiment']==exp:return k
        return None
    # Cage / earmark lookup is specific to an experiment and uses explicit weight rows.
    cage_map=collections.defaultdict(set);ear_map=collections.defaultdict(set)
    for f,w in books.items():
        if 'Metabolic Biochemical outcomes' not in w:continue
        exp=experiment(f);s=w['Metabolic Biochemical outcomes']
        for row in s:
            if len(row)<4:continue
            alias=text(row[1].value);cage=text(row[3].value);ear=row[2].value
            if alias.startswith('HH1-') and re.fullmatch(r'EHH1-\d+',cage):
                mid=resolve(alias,exp)
                if mid:
                    cage_map[(exp,int(cage.split('-')[-1]),text(ear))].add(mid)
                    ear_map[(exp,roster[mid]['diet'],text(ear))].add(mid)
    def add(f,s,r,c,mid,category,name,unit,organ='',panel='',gate='',denominator='',timepoint='endpoint',raw_id='',hold='',header='',id_metadata=None):
        cell=books[f][s].cell(r,c);raw=cell.value;v=raw;formula='';reasons=[]
        if hold:reasons.append(hold)
        if not mid:reasons.append('ID_NOT_IN_ROSTER_OR_AMBIGUOUS')
        if cell.data_type=='f':formula=raw;v=cached[f][s][cell.coordinate].value;reasons.append('SOURCE_FORMULA_REQUIRES_REVIEW')
        missing=''
        if v is None:missing='Blank source cell'
        elif isinstance(v,str):
            if v.strip().lower() in ('n/a','na','keine probe','-','nd','not measured'):missing=v;v=None
            else:reasons.append('NON_NUMERIC_MEASUREMENT');v=None
        elif not isinstance(v,(int,float)) or isinstance(v,bool) or not math.isfinite(v):reasons.append('INVALID_NUMBER');v=None
        scale=100 if unit=='%' and '%' in cell.number_format else 1
        normalized=v*scale if v is not None else None
        if normalized is not None and unit=='%' and name!='Body weight gain' and not 0<=normalized<=100:reasons.append('PERCENT_OUT_OF_RANGE')
        if normalized is not None and normalized<0 and name not in ('MFI','Body weight gain'):reasons.append('NEGATIVE_VALUE')
        # Red highlights are annotations requiring interpretation, not automatic exclusion.
        if red_annotation(cell):reasons.append('SOURCE_COLOR_ANNOTATION')
        identity=[category,name,unit,organ,panel,gate,denominator]
        metric='M'+digest(identity)
        defs.setdefault(metric,dict(metric_id=metric,category=category,name=name,unit=unit,organ=organ,panel=panel,gate=gate,display_gate=gate.rsplit('/',1)[-1],denominator=denominator))
        rec=dict(mouse_id=mid or '',metric_id=metric,timepoint=timepoint,replicate='1',value=normalized,missing_reason=missing,status='review' if reasons else ('missing' if v is None else 'ready'),review_reason='; '.join(sorted(set(reasons))),raw_id=text(raw_id),raw_value=raw,source_formula=formula,source_format=cell.number_format,scale_factor=scale,source_header=header,source_file=f,source_sheet=s,source_cell=cell.coordinate)
        rec.update(id_metadata or {})
        records.append(rec);used.add((f,s,cell.coordinate))
    for f,w in books.items():
        if f=='Mouse-info.xlsx':continue
        exp=experiment(f)
        ds=w['Description - Experiment'];title=text(ds['A8'].value)
        if re.sub(r'\D','',title)!=re.sub(r'\D','',exp):issue('EXPERIMENT_TITLE_MISMATCH',f,ds.title,'A8',title+'; file '+exp,action='Roster experiment retained')
        for sn in ['FACS panels Liver','FACS panels Gut']:
            s=w[sn];organ='Liver' if 'Liver' in sn else 'Gut';panel='Gut DC Panel' if organ=='Gut' else '';block=None
            for r in range(1,s.max_row+1):
                a=text(s.cell(r,1).value);b=text(s.cell(r,2).value)
                if a.lower() in ('t cell panel','treg panel'):panel='T Cell Panel' if a.lower()=='t cell panel' else 'Treg Panel';block=None
                if b in ('Frequency','MFI','Count'):
                    block=(r,b);continue
                if not block or not (isinstance(s.cell(r,2).value,(int,float)) or re.search(r'\.fcs$',b,re.I)):continue
                mid=resolve(b,exp)
                # Gut copies use authoritative IDs even when the containing filename differs.
                if organ=='Gut' and isinstance(s.cell(r,2).value,(int,float)):
                    k=str(int(s.cell(r,2).value));mid=k if k in roster else None
                if mid and roster[mid]['experiment']!=exp:issue('SOURCE_EXPERIMENT_MISMATCH',f,sn,f'B{r}',f'{exp} contains {roster[mid]["experiment"]} mouse',mid,'Retain roster experiment; deduplicate exact observations')
                hr,stat=block
                for c in range(3,s.max_column+1):
                    h=text(s.cell(hr,c).value)
                    if not h:continue
                    gate,_,statlabel=h.partition(' | ');den='';hold=''
                    if stat=='Frequency':
                        den=statlabel.replace('Freq. of ','') if statlabel else ''
                        if not den:hold='FREQUENCY_DENOMINATOR_UNSPECIFIED'
                    name='Absolute Count' if stat=='Count' else ('MFI '+statlabel if stat=='MFI' else 'Frequency')
                    if stat=='Count':den='Calculated cells per microlitre (user confirmed 2026-11-10)'
                    add(f,sn,r,c,mid,'Flow cytometry',name,{'Count':'cells/µL','MFI':'a.u.','Frequency':'%'}[stat],organ,panel,gate,den,raw_id=b,hold=hold,header=h)
        s=w['Liver Histology and genes']
        hist_headers=[r for r in range(1,s.max_row+1) if 'PSR' in text(s.cell(r,3).value).upper() and any(x in text(s.cell(r,4).value).upper() for x in ('HE','H&E'))]
        hr=hist_headers[0] if len(hist_headers)==1 else None
        # Theme colors carry meaning only through an explicit source legend.
        tumor_legends=[cell for row in s for cell in row
                       if text(cell.value).casefold() in ('mouse which has tumor','mouse which has tumour')
                       and cell.fill.patternType=='solid']
        for r in range((hr+1) if hr else s.max_row+1,s.max_row+1):
            id_cell=s.cell(r,1);raw=id_cell.value
            normalized,annotation=histology_id(raw)
            columns=[3,4]+[c for c in range(6,s.max_column+1) if text(s.cell(hr,c).value)]
            has_values=any(s.cell(r,c).value is not None for c in columns)
            if not normalized and not has_values:continue
            # User confirmed 2026-12-09: tumor/tumour is a mouse condition note,
            # not a separate tissue specimen. Other suffix meanings remain unresolved.
            condition=annotation if annotation.casefold() in ('tumor','tumour') else ''
            candidate=resolve(normalized,exp) if normalized else None
            mid=candidate if not annotation or condition else None
            holds=[]
            for legend in tumor_legends:
                if id_cell._style and legend._style and id_cell._style.fillId==legend._style.fillId:
                    issue('SOURCE_CONDITION_LEGEND_REQUIRES_REVIEW',f,s.title,id_cell.coordinate,
                          f'ID {text(raw)!r} matches tumor legend {legend.coordinate}; roster note: {roster.get(candidate,{}).get("note","") or "none"}.',
                          candidate or '', 'Compare source legend, experiment description and mouse notes; do not infer exclusion or overwrite notes')
            if annotation and not condition:holds.append('ANNOTATED_MOUSE_ID_REQUIRES_REVIEW')
            if red_annotation(id_cell):holds.append('SOURCE_ID_COLOR_ANNOTATION')
            if id_cell.data_type=='f':holds.append('SOURCE_ID_FORMULA_REQUIRES_REVIEW')
            metadata=dict(normalized_source_id=normalized, candidate_mouse_id=candidate or '',
                          source_id_annotation=annotation, source_id_cell=id_cell.coordinate,
                          mouse_condition_note=condition)
            if (annotation and not condition) or not mid:
                issue('ANNOTATED_MOUSE_ID_REQUIRES_REVIEW' if annotation else 'HISTOLOGY_ID_REQUIRES_REVIEW',
                      f,s.title,id_cell.coordinate,
                      f'Source ID {text(raw)!r}; normalized ID {normalized or "unresolved"}; annotation {annotation or "none"}. Measurements held.',
                      action='Confirm mouse identity and annotation meaning; do not strip tissue or condition labels')
            for c,name in [(3,'PSR'),(4,'HE')]:
                add(f,s.title,r,c,mid,'Histology',name,'%',organ='Liver',raw_id=raw,
                    header=text(s.cell(hr,c).value),hold='; '.join(holds),id_metadata=metadata)
            for c in range(6,s.max_column+1):
                h=text(s.cell(hr,c).value)
                if h:
                    unit_hold=[] if any('fold change' in text(cell.value).lower() for row in s.iter_rows(max_row=hr) for cell in row) else ['QPCR_UNIT_REQUIRES_REVIEW']
                    correction=confirmed_gene_symbol(f,source_hashes.get(f,''),s.title,s.cell(hr,c))
                    name=correction['canonical_symbol'] if correction else h
                    add(f,s.title,r,c,mid,'qPCR',name,'fold change',organ='Liver',raw_id=raw,
                        hold='; '.join(holds+unit_hold),header=h,
                        id_metadata={**metadata,**({'gene_symbol_correction':correction} if correction else {})})
        s=w['Neutrophil panels'];organ='';headers={};explicit_exclusions=False
        for r in range(1,s.max_row+1):
            title=text(s.cell(r,2).value).lower()
            if 'granulopoiesis panel for' in title:
                organ='Spleen' if 'spleen' in title else 'Liver';headers={}
                explicit_exclusions=any(text(cell.value).casefold()=='all tumour mice excluded and highlighted in red' for cell in s[r])
            if text(s.cell(r,4).value).startswith('%Neu'):headers={c:text(s.cell(r,c).value) for c in range(4,s.max_column+1) if s.cell(r,c).value};continue
            sample=text(s.cell(r,3).value)
            if not headers or not sample.lower().endswith('.fcs'):continue
            mid=resolve(sample,exp)
            # The documented exclusion is row-wide, including the sample label.
            # Without that exact source legend retain the conservative panel hold.
            excluded=any(red_annotation(s.cell(r,c)) for c in (2,3,*headers))
            hold=('SOURCE_EXCLUDED_TUMOUR_ROW' if excluded else '') if explicit_exclusions else 'PANEL_EXCLUSION_ANNOTATIONS_REQUIRE_REVIEW'
            for c,h in headers.items():
                count=h.startswith('#');gate=h.replace('%','').replace('#','').replace(' in singlet','').replace(' insinglet','').replace(' count','').strip()
                add(f,s.title,r,c,mid,'Flow cytometry','Absolute Count' if count else 'Frequency','cells/µL' if count else '%',organ,'Granulopoiesis Panel',gate,'Calculated cells per microlitre (user confirmed 2026-11-10)' if count else 'singlet',raw_id=sample,hold=hold,header=h)
        s=w['Metabolic Biochemical outcomes'];sn=s.title
        # Locate ID/Lab-ID headers instead of assuming they are in B/C.
        weight_headers=[(r,c) for r in range(1,s.max_row+1) for c in range(1,s.max_column)
                        if text(s.cell(r,c).value)=='ID' and text(s.cell(r,c+1).value)=='Lab-ID']
        dated=[s.cell(r,c) for r,idc in weight_headers for c in range(idc+2,s.max_column+1)
               if isinstance(s.cell(r,c).value,dt.datetime)]
        # A contradictory full-date timeline also makes the apparently valid
        # dates in these blocks unsafe. Keep all dates verbatim for review.
        def weight_date(cell):return confirmed_weight_date(f,source_hashes.get(f,''),sn,cell)
        timeline_bad=any(weight_date(cell).year<2020 for cell in dated) or any(
            weight_date(later).date()<weight_date(earlier).date() for earlier,later in zip(dated,dated[1:]))
        if timeline_bad:
            issue('DATE_TIMELINE_REQUIRES_REVIEW',f,sn,','.join(cell.coordinate for cell in dated),
                  '; '.join(f'{cell.coordinate}={cell.value.isoformat()}' for cell in dated),
                  action='Confirm the full timeline, including yearless and repeated dates, before importing new weights')
        for hi,(hr,idc) in enumerate(weight_headers):
            last_date=None;columns=[]
            for c in range(idc+2,s.max_column+1):
                hv=weight_date(s.cell(hr,c));h=text(s.cell(hr,c).value);hold='';timepoint='endpoint';name='';unit='';organ=''
                if isinstance(hv,dt.datetime):
                    name='Body weight';unit='g';timepoint=hv.date().isoformat()
                    if hv.year<2020 or (last_date and hv.date()<=last_date):hold='DATE_ORDER_OR_YEAR_REQUIRES_REVIEW'
                    else:last_date=hv.date()
                    if timeline_bad:hold='; '.join(filter(None,[hold,'DATE_TIMELINE_REQUIRES_REVIEW']))
                elif re.fullmatch(r'\d{1,2}\.\d{1,2}\.?',h):name='Body weight';unit='g';timepoint='source-date:'+h;hold='DATE_YEAR_UNSPECIFIED'
                elif any(x in h.lower() for x in ('liver','bat','scwat','sc wat','gowat')):
                    name='Tissue weight';organ='Liver' if 'liver' in h.lower() else ('BAT' if 'bat' in h.lower() else ('scWAT' if 'sc' in h.lower() else 'goWAT'));unit='g' if '(g)' in h else '';hold='' if unit else 'TISSUE_WEIGHT_UNIT_UNSPECIFIED'
                elif 'weight gain' in h.lower():name='Body weight gain';unit='%' if '%' in h else 'g';hold='DERIVED_ENDPOINT_REQUIRES_REVIEW'
                else:continue
                if hold:issue(hold,f,sn,s.cell(hr,c).coordinate,h)
                columns.append((c,name,unit,organ,timepoint,hold,h))
            end=weight_headers[hi+1][0] if hi+1<len(weight_headers) else s.max_row+1
            for r in range(hr+1,end):
                alias=text(s.cell(r,idc).value)
                has_values=any(s.cell(r,col[0]).value is not None for col in columns)
                if not alias.startswith('HH1-') and not (not alias and has_values and isinstance(s.cell(r,idc+1).value,(int,float))):break
                mid=resolve(alias,exp) if alias else None
                if not alias:issue('MISSING_MOUSE_ID',f,sn,s.cell(r,idc).coordinate,'Weight row has measurements but no ID. Values held.')
                for c,name,unit,organ,timepoint,hold,h in columns:
                    add(f,sn,r,c,mid,'Metabolic outcome',name,unit,organ=organ,timepoint=timepoint,raw_id=alias,
                        hold='; '.join(filter(None,[hold,'MISSING_MOUSE_ID' if not alias else ''])),header=h,
                        id_metadata={'source_id_cell':s.cell(r,idc).coordinate,'source_header_cell':s.cell(hr,c).coordinate,
                                     **({'date_correction':{'original_date':text(s.cell(hr,c).value),'corrected_date':timepoint,
                                         'reason':EXP9_L4_DATE_REASON if f=='Exp 9.xlsx' and s.cell(hr,c).coordinate=='L4' else
                                                  {'Exp 4.xlsx':EXP4_DATE_REASON,'Exp 8.xlsx':EXP8_DATE_REASON,'Exp 9.xlsx':EXP9_DATE_REASON}[f],
                                         'source_sha256':source_hashes.get(f,'')}} if weight_date(s.cell(hr,c))!=s.cell(hr,c).value else {})})
        for hr in range(1,s.max_row+1):
            if text(s.cell(hr,1).value)!='EXP' or text(s.cell(hr,5).value)!='Cholesterin':continue
            started=False
            for r in range(hr+1,s.max_row+1):
                raw=s.cell(r,4).value
                valid=isinstance(raw,(float,int)) and isinstance(s.cell(r,1).value,(float,int))
                if not valid:
                    if started:break
                    continue
                started=True
                for c,name in [(5,'Total Cholesterol'),(6,'Glucose'),(7,'Triglycerides'),(8,'HDL-C'),(9,'LDL-C'),(10,'ALAT'),(11,'ASAT')]:
                    u=text(s.cell(hr+1,c).value);u=u if u in ('mmol/L','uKat/L') else ''
                    add(f,sn,r,c,resolve(raw,exp),'Metabolic outcome',name,u,raw_id=raw,hold='' if u else 'SERUM_UNIT_UNSPECIFIED',header=text(s.cell(hr,c).value))
        blocks=[]
        for r in range(12,s.max_row+1):
            vals={c:text(s.cell(r,c).value) for c in range(1,s.max_column+1)}
            starts=[c for c,v in vals.items() if v in ('ITT','OGTT','oGTT','ipGTT')]
            if starts:
                blocks=[dict(test=vals[c],start=c,end=starts[i+1]-1 if i+1<len(starts) else s.max_column,head=None,cage=None) for i,c in enumerate(starts)]
                continue
            for block in blocks:
                local={c:v for c,v in vals.items() if block['start']<=c<=block['end']}
                if 'ID' in local.values() and '0' in local.values():
                    block.update(head=r,idc=next(c for c,v in local.items() if v=='ID'),times={c:int(v) for c,v in local.items() if v in ('0','15','30','60','90','120')})
                    continue
                if not block['head']:continue
                test=block['test'];head=block['head'];times=block['times']
                raw=s.cell(r,block['idc']).value
                weights=[c for c in range(block['start'],min(times)) if text(s.cell(head,c).value)=='Bodyweight']
                if raw is None and not any(isinstance(s.cell(r,c).value,(int,float)) or s.cell(r,c).data_type=='f' for c in [*times,*weights]):continue
                if raw is None:
                    issue('MISSING_MOUSE_ID',f,sn,s.cell(r,block['idc']).coordinate,
                          f'{test} row has measurements but no ID. Values held; row order is not an identity.')
                # Each side-by-side table has its own ID, cage, times and test-day weight.
                pyrets=[v for c,v in local.items() if c<min(times) and v.startswith('HH1-')]
                mid=resolve(pyrets[0],exp) if pyrets else None
                if not pyrets:
                    if exp=='Exp2':mid=resolve(raw,exp)
                    elif exp in ('Exp3','Exp4') and (isinstance(raw,str) and '/' in raw or exp=='Exp4' and test!='ITT'):
                        try:n=int(float(text(raw).split('/')[0]));mid=resolve('HH1-'+str(n).zfill(5),exp)
                        except (ValueError,TypeError):mid=None
                    elif exp=='Exp4':
                        candidates=ear_map[(exp,diet(local.get(block['start'],'')),text(raw))];mid=next(iter(candidates)) if len(candidates)==1 else None
                    elif exp in ('Exp6','Exp7'):
                        if isinstance(s.cell(r,block['start']).value,(int,float)):block['cage']=int(s.cell(r,block['start']).value)
                        candidates=cage_map[(exp,block['cage'],text(raw))];mid=next(iter(candidates)) if len(candidates)==1 else None
                for c,minute in times.items():add(f,sn,r,c,mid,'Metabolic outcome',test,'',timepoint=f'{minute} min',raw_id=pyrets[0] if pyrets else raw,hold='GLUCOSE_UNIT_UNSPECIFIED'+('; MISSING_MOUSE_ID' if raw is None else ''),header=str(minute),id_metadata={'source_id_cell':s.cell(r,block['idc']).coordinate,'source_header_cell':s.cell(head,c).coordinate})
                for c in range(block['start'],min(times)):
                    if text(s.cell(head,c).value)=='Bodyweight':add(f,sn,r,c,mid,'Metabolic outcome','Body weight','g',timepoint=test+' test day',raw_id=raw,hold='TEST_DAY_WEIGHT_UNIT_UNSPECIFIED'+('; MISSING_MOUSE_ID' if raw is None else ''),id_metadata={'source_id_cell':s.cell(r,block['idc']).coordinate,'source_header_cell':s.cell(head,c).coordinate})
    # Exact duplicates merge only at the complete observation identity. Conflicts hold all versions.
    buckets=collections.defaultdict(list)
    for rec in records:
        key=(rec['mouse_id'],rec['metric_id'],rec['timepoint'],rec['replicate'])
        if not rec['mouse_id']:key+= (rec['source_file'],rec['source_sheet'],rec['source_cell'])
        buckets[key].append(rec)
    consolidated=[];duplicates=0
    for key,rs in buckets.items():
        versions=collections.defaultdict(list)
        for rec in rs:versions[(rec['value'],rec['missing_reason'],rec['review_reason'])].append(rec)
        conflict=len({(x['value'],x['missing_reason']) for x in rs})>1
        for ix,vs in enumerate(versions.values()):
            rec=vs[0].copy();rec['record_id']='O'+digest([key,ix]);rec['source_count']=len(vs);duplicates+=len(vs)-1
            if conflict:rec['status']='review';rec['review_reason']+='; CONFLICTING_OBSERVATIONS'
            consolidated.append(rec)
            for source in vs:links.append(dict(record_id=rec['record_id'],source_file=source['source_file'],source_sheet=source['source_sheet'],source_cell=source['source_cell'],raw_value=source['raw_value'],source_formula=source['source_formula'],source_format=source['source_format'],scale_factor=source['scale_factor'],source_header=source['source_header'],raw_id=source['raw_id'],**{k:source[k] for k in ('normalized_source_id','candidate_mouse_id','source_id_annotation','source_id_cell','source_header_cell','mouse_condition_note','date_correction','gene_symbol_correction') if k in source}))
    # Complete cell archive: annotations, formula text and out-of-roster material are retained.
    source_cells=[]
    for f,w in (books.items() if archive_cells else []):
        for s in w:
            for row in s:
                for cell in row:
                    if cell.value is None:continue
                    source_cells.append(dict(source_file=f,source_sheet=s.title,cell=cell.coordinate,value=cell.value,cached_value=cached[f][s.title][cell.coordinate].value,number_format=cell.number_format,fill=str(cell.fill.fgColor.index),font_color=str(cell.font.color.index if cell.font.color else ''),extracted_measurement=(f,s.title,cell.coordinate) in used))
    counts=collections.Counter(r['status'] for r in consolidated)
    for reason,n in collections.Counter(reason for r in consolidated for reason in r['review_reason'].split('; ') if reason).items():issue(reason,'','','',f'{n} observations; filter Measurements.review_reason')
    unresolved=collections.defaultdict(list)
    for rec in consolidated:
        if not rec['mouse_id']:unresolved[(rec['source_file'],rec['raw_id'])].append(rec)
    for (f,raw_id),rs in unresolved.items():
        issue('UNRESOLVED_MOUSE_ID',f,rs[0]['source_sheet'],rs[0]['source_cell'],f'Source ID {raw_id}; {len(rs)} observations',action='Provide an explicit mapping to the current mouse roster, or confirm out of scope')
    for f,w in books.items():
        if 'Available Material for future' not in w:continue
        exp=experiment(f)
        wrong=[r[0].value for r in w['Available Material for future'] if isinstance(r[0].value,(int,float)) and str(int(r[0].value)) in roster and roster[str(int(r[0].value))]['experiment']!=exp]
        if wrong:issue('MATERIAL_ROSTER_FROM_OTHER_EXPERIMENT',f,'Available Material for future','',f'{len(wrong)} IDs belong to another experiment in Mouse-info; copied roster suspected')
    summary=dict(roster_count=len(roster),source_files=len(books),source_observations=len(records),consolidated_observations=len(consolidated),exact_duplicates_merged=duplicates,status_counts=dict(counts),metric_count=len(defs),source_cell_count=len(source_cells),review_count=len(reviews),roster_scope='Provided authoritative roster',production_uploaded=False)
    result=dict(summary=summary,mice=list(roster.values()),aliases=alias_rows,metrics=list(defs.values()),measurements=consolidated,provenance=links,review=reviews,sources=sources,source_cells=source_cells)
    for entry in inventories:
        f,sn=entry['source_file'],entry['sheet']
        extracted=[r for r in records if r['source_file']==f and r['source_sheet']==sn]
        entry['observations']=len(extracted)
        entry['status']='extracted' if extracted else ('empty' if not entry['nonempty_cells'] else 'reference')
        if sn not in ('Description - Experiment','File processing history','Available Material for future'):
            unhandled=[c.coordinate for row in books[f][sn] for c in row if (c.data_type=='f' or isinstance(c.value,(int,float))) and (f,sn,c.coordinate) not in used]
            entry['unmapped_numeric_count']=len(unhandled)
            entry['unmapped_numeric_cells']=unhandled
            if unhandled:
                # This includes identifiers/timepoint headers. It is coverage evidence, not a claim that every cell is a lost measurement.
                issue('UNMAPPED_NUMERIC_CELLS',f,sn,','.join(unhandled[:12]),f'{len(unhandled)} numeric/formula cells not mapped as observations (may include IDs, dates and headers). Inspect source coverage.')
    result['coverage']=inventories
    result['summary']['review_count']=len(reviews)
    assert len(records)==len(consolidated)+duplicates
    return result


def run(root, output):
    files=sorted(root.glob('*.xlsx'));hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    books={p.name:openpyxl.load_workbook(p,data_only=False) for p in files}
    cached={p.name:openpyxl.load_workbook(p,data_only=True) for p in files}
    roster={}
    rs=books['Mouse-info.xlsx'].active
    for offset in (0,6):
        exp=''
        for r in range(2,rs.max_row+1):
            if rs.cell(r,offset+1).value:exp=re.sub(r'\s+','',text(rs.cell(r,offset+1).value))
            mid=rs.cell(r,offset+2).value
            if not isinstance(mid,(int,float)):continue
            mid=str(int(mid));raw=text(rs.cell(r,offset+3).value);week=re.search(r'(\d+)\s*weeks',raw)
            if mid in roster:raise ValueError('Duplicate authoritative roster ID: '+mid)
            roster[mid]=dict(mouse_id=mid,experiment=exp,diet=diet(raw),weeks=int(week[1]) if week else None,group=raw,notes=text(rs.cell(r,offset+4).value),source_file='Mouse-info.xlsx',source_sheet=rs.title,source_cell=rs.cell(r,offset+2).coordinate)
    try:
        sources=[dict(file=p.name,path=str(p.resolve()),sha256=hashes[p.name],bytes=p.stat().st_size) for p in files]
        result=extract(books,cached,roster,sources)
        for p in files:
            if hashlib.sha256(p.read_bytes()).hexdigest()!=hashes[p.name]:raise ValueError('Source changed during extraction')
        output.parent.mkdir(parents=True,exist_ok=True);output.write_text(json.dumps(result,ensure_ascii=False,default=str,allow_nan=False))
        print(json.dumps(result['summary'],indent=2))
    finally:
        for w in [*books.values(),*cached.values()]:w.close()


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--source',type=Path,required=True);ap.add_argument('--output',type=Path,required=True);a=ap.parse_args();run(a.source,a.output)
