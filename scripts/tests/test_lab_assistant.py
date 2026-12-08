import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts.app.lab_assistant import Catalog
from scripts.app.server import make_server
from scripts.app.service import Problem

def fixture():
    def row(id, date, scope, project, summary):
        return {'id': id, 'date': date, 'scope': scope, 'projects': [project],
                'heading': summary, 'summary': summary, 'status': '논의',
                'source': {'id': id, 'title': 'Research meeting', 'filename': 'meeting.txt',
                           'time': '00:01–00:10', 'sha256': 'a'*64, 'header_date': date},
                'excerpts': [{'time': '00:01–00:10', 'text': 'A curated excerpt.'}]}
    return {'schema_version': 1, 'updated_at': '2026-12-04',
            'projects': {'clinical_obesity': '임상적 비만', 'afthab_pm': 'Afthab'},
            'records': [row('one', '2026-11-01', 'internal', 'clinical_obesity', '임상적 비만 계획'),
                        row('two', '2026-12-04', 'internal', 'clinical_obesity', '임상적 비만 분석'),
                        row('ext', '2026-11-17', 'external', 'afthab_pm', 'Afthab 대식세포 RNA-seq')]}

class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)/'catalog.json'
        self.path.write_text(json.dumps(fixture()))
        self.catalog = Catalog(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_bilingual_scope_dates_and_unknown(self):
        for query in ('임상적 비만', 'clinical obesity'):
            self.assertEqual(self.catalog.search({'query': query})['total'], 2)
        self.assertEqual(self.catalog.search({'query': 'Afthab'})['total'], 0)
        self.assertEqual(self.catalog.search({'query': 'Afthab', 'scope':'external'})['results'][0]['id'], 'ext')
        self.assertEqual(self.catalog.search({'query':'비만', 'date_from':'2026-12-01'})['total'],1)
        self.assertEqual(self.catalog.search({'query':'우주선 발사'})['total'],0)
        self.assertEqual(self.catalog.search({'query':'연구실 사람 몇 명이야?'})['total'],0)
        self.assertEqual(self.catalog.search({'query':'개인 평가 TAC 비만'})['reason'],'outside_scope')

    def test_followup_explicit_context_and_invalid_filters(self):
        response = self.catalog.search({'query':'그 이후에는?', 'previous_query':'임상적 비만'})
        self.assertEqual(response['context_query'], '임상적 비만')
        self.assertEqual(response['total'], 2)
        for request in ({'query':''},{'query':'x'*501},{'query':'a','scope':'private'},
                        {'query':'a','date_from':'yesterday'},{'query':'a','date_from':'2026-12-04','date_to':'2026-01-01'}):
            with self.assertRaises(Problem): self.catalog.search(request)
        with self.assertRaises(Problem): self.catalog.evidence('../../catalog.json')
        self.assertNotIn('excerpts',self.catalog.search({'query':'비만'})['results'][0])

class HTTPTests(CatalogTests):
    def setUp(self):
        super().setUp()
        self.server = make_server('127.0.0.1',0,Path(self.tmp.name)/'lab.sqlite',lab_assistant_catalog=self.path)
        self.thread = threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
        self.server.store.create_user('preview', 'preview-test-password', setup=True)
        self.token,self.user=self.server.store.login('preview','preview-test-password')

    def tearDown(self):
        self.server.shutdown(); self.server.server_close(); self.thread.join()
        super().tearDown()

    def request(self,path,body=None,authenticated=True,csrf=True):
        headers={}
        if authenticated: headers['Cookie']=self.server.session_cookie+'='+self.token
        if csrf: headers['X-CSRF-Token']=self.user['csrf']
        if body is not None: headers['Content-Type']='application/json'
        conn=http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=5)
        conn.request('POST' if body is not None else 'GET',path,json.dumps(body) if body is not None else None,headers)
        response=conn.getresponse(); result=(response.status,response.read()); conn.close();return result

    def test_auth_csrf_and_evidence_projection(self):
        self.assertEqual(self.request('/api/lab-assistant/catalog',authenticated=False)[0],401)
        self.assertEqual(self.request('/api/lab-assistant/search',{'query':'비만'},csrf=False)[0],403)
        status,body=self.request('/api/lab-assistant/search',{'query':'비만'})
        self.assertEqual(status,200); self.assertEqual(json.loads(body)['total'],2)
        status,body=self.request('/api/lab-assistant/evidence/one')
        self.assertEqual(status,200); self.assertIn(b'A curated excerpt.',body)
        self.assertNotIn(str(self.path).encode(),body)
        self.assertEqual(self.request('/api/lab-assistant/evidence/%2E%2E%2Fcatalog.json')[0],404)
        self.assertEqual(self.request('/api/lab-assistant/search',{'query':'x'*20000})[0],413)

    def test_disabled_and_hosted(self):
        with patch.object(self.server,'lab_assistant',None):
            self.assertEqual(self.request('/api/lab-assistant/catalog')[0],404)
            self.assertEqual(self.request('/lab-assistant/')[0],404)
        with patch.object(self.server,'hosted',True):
            self.assertEqual(self.request('/api/lab-assistant/catalog')[0],404)
            self.assertEqual(self.request('/lab-assistant/app.js')[0],404)
        with self.assertRaises(ValueError):
            make_server('0.0.0.0',0,Path(self.tmp.name)/'unused.sqlite',lab_assistant_catalog=self.path)

if __name__ == '__main__': unittest.main()
