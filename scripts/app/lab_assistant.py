"""Read-only retrieval of an explicitly curated meeting snapshot. No model or network."""
import json
import math
import re
import unicodedata
from collections import Counter
from datetime import date
from pathlib import Path
from scripts.app.service import Problem

ALIASES = {
    'neutrophil_rnaseq': '호중구 neutrophil trishla 트리슐라 rnaseq rna sequencing 전사체 pca deg gsea',
    'glycemia_infection': '혈당 감염 전당뇨 당뇨 단백체 대사체 ukb biobank hba1c infection glycemia proteomics metabolomics',
    'masld_mouse': 'sol 솔 마우스 식이 면역세포 masld mouse cd8 cd4 singlecell 단일세포',
    'masld_epidemiology': 'masld 역학 간질환 섬유화 fibrosis pejman 페이만',
    'clinical_obesity': '임상적 비만 clinical obesity 성준 sungjoon',
    'cohort_validation': '코호트 검증 cohort validation nako 나코 alejandro 알레한드로 덴마크',
    'perimed': 'perimed 페리메드 ogtt 영양 단식 데이터 통합',
    'lab_data_platform': '플랫폼 sanctuary 생츄어리 데이터 통합 mouse flowjo 엑셀 웹사이트',
    'infrastructure': 'hpc 서버 클러스터 컴퓨터 파이프라인 재현성 코드 github',
    'afthab_pm': 'afthab 아프탑 아프타브 외부 pm 미세먼지 대식세포 macrophage m1 m2',
    'anushka_gut': 'anushka 아누슈카 장 면역 미생물군 대식세포 수지상세포',
}
STOP = set('우리 연구 연구실 기록 회의 내용 관련 대해 대한 알려줘 알려주세요 무엇 어떻게 지금 최신 진행 상황 상태 누가 맡기로 했어 몇 그 이후 다음 the a an of in is was what how about please'.split())
FOLLOWUP = re.compile(r'^(그\s*)?(이후|다음|후속|최근|최신|더\s*자세|근거|출처)|^(and then|what next|more|sources?)\b', re.I)

def tokens(value):
    value = unicodedata.normalize('NFKC', value).lower()
    words = re.findall(r'[a-z0-9]+|[가-힣]+', value)
    found = []
    for word in words:
        if word in STOP:
            continue
        found.append(word)
        if re.fullmatch('[가-힣]+', word) and len(word) > 2:
            found.extend('~'+word[i:i+2] for i in range(len(word)-1) if word[i:i+2] not in STOP)
    return Counter(found)

class Catalog:
    def __init__(self, path):
        payload = json.loads(Path(path).read_text(encoding='utf-8'))
        if payload.get('schema_version') != 1:
            raise ValueError('Unsupported lab assistant catalog version')
        self.updated = payload['updated_at']
        self.projects = payload['projects']
        self.records = payload['records']
        self.by_id = {r['id']: r for r in self.records}
        if len(self.by_id) != len(self.records):
            raise ValueError('Duplicate evidence IDs')
        self.index = [tokens(' '.join([r['heading'], r['summary'], r['source']['title'],
                        *[ALIASES.get(k, '') for k in r['projects']]])) for r in self.records]
        df = Counter(term for doc in self.index for term in doc)
        self.idf = {term: math.log(1 + len(self.records)/(1+count)) for term, count in df.items()}

    def metadata(self):
        dates = [r['date'] for r in self.records]
        return {'updated_at': self.updated, 'record_count': len(dates),
                'source_count': len({r['source']['id'] for r in self.records}),
                'date_from': min(dates) if dates else None, 'date_to': max(dates) if dates else None,
                'projects': self.projects, 'mode': 'retrieval_only'}

    @staticmethod
    def brief(record):
        return {k: record[k] for k in ('id', 'date', 'heading', 'summary', 'status', 'scope', 'projects', 'source')}

    def evidence(self, record_id):
        record = self.by_id.get(record_id)
        if record is None:
            raise Problem('Evidence not found.', 404)
        return {**self.brief(record), 'excerpts': record['excerpts']}

    def search(self, request):
        query = request.get('query', '')
        previous = request.get('previous_query', '')
        if not isinstance(query, str) or not 1 <= len(query.strip()) <= 500:
            raise Problem('Enter a search of 1–500 characters.')
        if not isinstance(previous, str) or len(previous) > 500:
            raise Problem('Invalid previous query.')
        scope, project = request.get('scope', 'internal'), request.get('project', '')
        if scope not in ('internal', 'external', 'all') or project not in ('', *self.projects):
            raise Problem('Unknown project or scope.')
        bounds = [request.get(k, '') for k in ('date_from', 'date_to')]
        for bound in bounds:
            if not isinstance(bound, str):
                raise Problem('Invalid date.')
            if bound:
                try:
                    if date.fromisoformat(bound).isoformat() != bound:
                        raise ValueError()
                except ValueError:
                    raise Problem('Use YYYY-MM-DD dates.')
        start, end = bounds
        if start and end and start > end:
            raise Problem('Start date must be before end date.')
        context = previous.strip() if previous and FOLLOWUP.search(query.strip()) else ''
        terms = tokens(query + ' ' + context)
        result = []
        # Evaluation/contract material is not part of this shared research snapshot.
        restricted = re.search(r'\b(tac|salary|contract|authorship)\b|계약|급여|개인\s*평가|저자\s*순서', query, re.I)
        if not restricted:
            for record, doc in zip(self.records, self.index):
                if scope != 'all' and record['scope'] != scope:
                    continue
                if project and project not in record['projects']:
                    continue
                if (start and record['date'] < start) or (end and record['date'] > end):
                    continue
                matches = terms.keys() & doc.keys()
                if not any(not t.startswith('~') for t in matches) and len(matches) < 2:
                    continue
                score = sum(self.idf[t] * (1 if t.startswith('~') else 2)
                            * min(doc[t], 3) / (1 + .002*sum(doc.values())) for t in matches)
                if score >= 1.5:
                    result.append((score, record))
        result.sort(key=lambda pair: (pair[0], pair[1]['date']), reverse=True)
        selected = [self.brief(r) for _, r in result[:8]]
        return {'query': query.strip(), 'context_query': context, 'mode': 'retrieval_only',
                'reason': 'outside_scope' if restricted else ('matched' if selected else 'no_match'),
                'total': len(result), 'results': selected, 'updated_at': self.updated,
                'filters': {'scope': scope, 'project': project, 'date_from': start, 'date_to': end}}
