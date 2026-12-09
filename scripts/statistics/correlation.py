"""Pairwise mouse-level Pearson correlations; source values never changed."""
import hashlib,json,math,re,warnings
from collections import defaultdict
from scripts.app.strains import strain_for_id

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,allow_nan=False).encode()).hexdigest()

def dataset(snapshot,infection=None):
    mice={str(m['mouse_id']):{k:m.get(k,'') for k in ('mouse_id','experiment','diet','weeks','group_name','excluded','strain')} for m in snapshot['mice']}
    for m in mice.values():
        m['study_type']=snapshot.get('experiment_types',{}).get(m['experiment'],'unclassified')
    metrics={str(m['id']):dict(m) for m in snapshot['metrics']}
    rows=[dict(r) for r in snapshot['measurements']]
    infection=infection or {}
    roster={str(r.get('perakakis_id')):r for r in infection.get('infection_roster',{}).get('records',[])}
    # Infection timepoints are explicit dpi. Never turn censoring time into a continuous outcome.
    for study in infection.get('studies',[]):
        for r in study.get('records',[]):
            mid=str(r.get('perakakis_id') or r['mouse_id']);meta=roster.get(mid,{})
            m=mice.setdefault(mid,{'mouse_id':mid,'experiment':study['name'],'diet':meta.get('diet',r.get('group','')),'group_name':r.get('group',''),'weeks':str(meta.get('age_weeks','')),'excluded':0,'strain':r.get('strain') or strain_for_id(r.get('perakakis_id'))})
            m['study_type']='infection'
            for point in r.get('weights',[]):
                metric='infection-weight'
                metrics[metric]={'id':metric,'name':'Body weight','unit':'g','organ':'','gate':'','parent_gate':'','denominator':'','identity':json.dumps({'panel':'Infection body weight'})}
                rows.append({'id':f"{study['name']}:{mid}:{point['day']}",'mouse_id':mid,'metric_id':metric,'timepoint':f"{point['day']} dpi",'replicate':'1','value':point.get('weight'),'source_cell':point.get('cell','')})
    files={u['id']:u['filename'] for u in snapshot.get('uploads',[])}
    inferred=defaultdict(set)
    for r in rows:
        filename=files.get(r.get('upload_id'),'')
        panel='Treg Panel' if re.search(r'\bt[ _-]*reg(?:s)?\b',filename,re.I) else 'T Cell Panel' if re.search(r'\bt[ _-]*cells?\b',filename,re.I) else 'Unspecified panel'
        inferred[str(r['metric_id'])].add(panel)
    features={};values=defaultdict(lambda:defaultdict(list))
    for row in rows:
        metric=metrics.get(str(row['metric_id']))
        if not metric or str(row['mouse_id']) not in mice:continue
        key=json.dumps([str(metric['id']),str(row['timepoint']),str(row['replicate'])],separators=(',',':'))
        if key not in features:
            try:identity=json.loads(metric.get('identity','{}'))
            except (ValueError,TypeError):identity={}
            if not isinstance(identity,dict):identity={}
            name=metric.get('name','');gate=metric.get('gate','')
            histology=name.upper() in ('HE','PSR') or 'histolog' in identity.get('category','').lower()
            panel=identity.get('panel') or ('Histology' if histology else next(iter(inferred[str(metric['id'])])) if gate and len(inferred[str(metric['id'])])==1 else 'Mixed / unspecified panels' if gate else 'Metabolic outcomes')
            statistic='Frequency' if name in ('Frequency','Freq. of Parent') else 'MFI' if name.startswith('Geometric Mean') else name if gate else 'Value'
            label=(gate.split('/')[-1] if gate else {'HE':'Steatosis (HE)','PSR':'Fibrosis (PSR)'}.get(name,name))
            features[key]={'key':key,'metric_id':metric['id'],'label':label,'name':name,'panel':panel,'statistic':statistic,'unit':metric.get('unit',''),'organ':metric.get('organ',''),'gate':gate,'denominator':metric.get('denominator',''),'timepoint':str(row['timepoint']),'replicate':str(row['replicate'])}
        values[key][str(row['mouse_id'])].append(row)
    labels=defaultdict(list)
    for f in features.values():labels[(f['panel'],f['organ'],f['statistic'],f['timepoint'],f['replicate'],f['label'])].append(f)
    for fs in labels.values():
        if len(fs)>1:
            for f in fs:f['label']+=f" [ID {f['metric_id']}]"
    for key,f in features.items():
        f['mouse_ids']=sorted(mid for mid,rs in values[key].items() if any(type(r['value']) in (int,float) and math.isfinite(r['value']) for r in rs))
    # Fingerprint includes selection metadata, source values and infection source version.
    revision=digest({'mice':mice,'features':features,'rows':rows})
    return {'revision':revision,'mice':list(mice.values()),'features':list(features.values())},values

def analyze(catalog,values,request,Problem):
    if not isinstance(request,dict):raise Problem('Invalid correlation request.')
    if request.get('revision')!=catalog['revision']:raise Problem('Data changed. Refresh the correlation dataset and try again.',409)
    features={f['key']:f for f in catalog['features']};roster={m['mouse_id']:m for m in catalog['mice']}
    def selection(name,known,limit):
        ids=request.get(name)
        if not isinstance(ids,list) or not ids or len(ids)>limit or any(not isinstance(i,str) or i not in known for i in ids) or len(set(ids))!=len(ids):raise Problem('Choose valid '+name+'.')
        return ids
    selected=selection('mouse_ids',roster,10000);xs=selection('x',features,100);ys=selection('y',features,100)
    if len(xs)*len(ys)>2500:raise Problem('Choose at most 2,500 heatmap cells.')
    mice={mid:roster[mid] for mid in selected if not roster[mid].get('excluded')}
    strains=sorted({m['strain'] for m in mice.values() if m.get('strain')})
    study_types={m.get('study_type') for m in mice.values()}
    mixed_studies={'infection','di'}<=study_types
    if (len(strains)>1 or mixed_studies) and request.get('acknowledge_mixed_strains') is not True:raise Problem('Different mouse strains are selected. Review the strain warning before combining them.',422)
    try:
        import numpy as np
        import scipy
        from scipy.stats import pearsonr,t,false_discovery_control
    except ImportError:raise Problem('Install the statistical requirements before calculating correlations.',503)
    cells=[];unique={}
    for y in ys:
        for x in xs:
            points=[];omitted=[]
            for mid,m in mice.items():
                a=values[x].get(mid,[]);b=values[y].get(mid,[])
                valid=lambda rs:len(rs)==1 and type(rs[0]['value']) in (int,float) and math.isfinite(rs[0]['value'])
                if not valid(a) or not valid(b):
                    omitted.append({'mouse_id':mid,'reason':'multiple observations' if len(a)>1 or len(b)>1 else 'missing paired value'});continue
                points.append({'mouse_id':mid,'experiment':m['experiment'],'diet':m['diet'],'strain':m['strain'],'x':a[0]['value'],'y':b[0]['value'],'x_record_id':a[0].get('id'),'y_record_id':b[0].get('id')})
            cell={'x':x,'y':y,'n':len(points),'r':None,'p':None,'q':None,'status':'unavailable','points':points,'omitted':omitted,'trend':[]}
            if x==y:cell['reason']='Same variable; self-correlation is not tested.'
            elif len(points)<3:cell['reason']='At least 3 paired mice are required.'
            else:
                a=np.array([p['x'] for p in points],dtype=float);b=np.array([p['y'] for p in points],dtype=float)
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter('always');corr=pearsonr(a,b)
                if caught or not math.isfinite(float(corr.statistic)) or not math.isfinite(float(corr.pvalue)):
                    cell['reason']='Constant or near-constant values; correlation is not reliable.'
                else:
                    cell.update(status='ok',r=float(corr.statistic),p=float(corr.pvalue))
                    pair=tuple(sorted((x,y)));unique.setdefault(pair,cell['p'])
                    centered=a-a.mean();sxx=float(np.sum(centered**2));slope=float(np.sum(centered*(b-b.mean()))/sxx);intercept=float(b.mean()-slope*a.mean())
                    residual=float(np.sum((b-(intercept+slope*a))**2)/(len(a)-2));critical=float(t.ppf(.975,len(a)-2))
                    for v in np.linspace(a.min(),a.max(),40):
                        fitted=intercept+slope*float(v);margin=critical*math.sqrt(max(0,residual)*(1/len(a)+(float(v)-float(a.mean()))**2/sxx))
                        cell['trend'].append({'x':float(v),'y':fitted,'low':fitted-margin,'high':fitted+margin})
            cells.append(cell)
    qvalues=dict(zip(unique,map(float,false_discovery_control(list(unique.values()),method='bh')))) if unique else {}
    for c in cells:
        if c['status']=='ok':c['q']=qvalues[tuple(sorted((c['x'],c['y']))) ]
    return {'revision':catalog['revision'],'method':'Pearson r (two-sided)','engine':'SciPy '+scipy.__version__,'correction':'Benjamini–Hochberg across unique valid variable pairs in this heatmap','tests':len(unique),'trend_method':'OLS linear fit; shaded band = 95% confidence interval for the mean response','selection':selected,'selected_n':len(selected),'included_n':len(mice),'globally_excluded_n':len(selected)-len(mice),'strains':strains,'unknown_strain_n':sum(not m.get('strain') for m in mice.values()),'x':[features[k] for k in xs],'y':[features[k] for k in ys],'cells':cells,'data_sha256':digest(cells)}
