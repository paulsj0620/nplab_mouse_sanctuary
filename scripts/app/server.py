#!/usr/bin/env python3
import subprocess
import re
import socket
import argparse, ipaddress, json, os, mimetypes, secrets, sqlite3, time, threading, traceback
from pathlib import Path
from scripts.paths import ROOT as PROJECT_ROOT
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http.cookies import SimpleCookie
from urllib.parse import urlparse, unquote, parse_qs, quote
from scripts.app.service import Store, Problem, dump
from scripts.app.security import LoginLimiter, client_ip

ROOT=PROJECT_ROOT

PORTAL_FILES = {
    '/': 'portal/index.html',
    '/hub/style.css': 'portal/style.css',
    '/hub/app.js': 'portal/app.js',
    '/hub/bridge.js': 'portal/bridge.js',
    '/hub/frame.css': 'portal/frame.css',
    '/hub/icons/mouse.png': 'mouse-cemetery.png',
    **{f'/hub/icons/{name}.png': f'portal/{name}.png'
       for name in ('portal', 'omics', 'singlecell')},
}

def portal_language(store, user_id, language=None):
    with sqlite3.connect(store.storage_path.parent / 'portal-preferences.sqlite') as db:
        db.execute('CREATE TABLE IF NOT EXISTS preferences (user_id INTEGER PRIMARY KEY, language TEXT NOT NULL)')
        if language is not None:
            db.execute('INSERT OR REPLACE INTO preferences VALUES (?,?)', (user_id, language))
        row = db.execute('SELECT language FROM preferences WHERE user_id=?', (user_id,)).fetchone()
    return {'language': row[0] if row else 'en', 'saved': row is not None}

def build_version():
    try:
        if (ROOT/'build.json').is_file():
            info=json.loads((ROOT/'build.json').read_text())
            commit=info.get('commit','')
            dirty=info.get('dirty',False)
        else:
            commit=subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True,stderr=subprocess.DEVNULL,timeout=3).strip()
            dirty=bool(subprocess.check_output(['git','-C',str(ROOT),'status','--porcelain','--untracked-files=no'],text=True,stderr=subprocess.DEVNULL,timeout=3).strip())
        if re.fullmatch(r'[0-9a-f]{40,64}',commit):
            return commit[:7]+(' (modified)' if dirty else '')
    except (OSError,ValueError,TypeError,subprocess.SubprocessError):
        pass
    return 'unknown'

def public_survival(payload):
    # Display IDs are public; mapping provenance remains internal.
    from scripts.app.strains import strain_for_id
    record_fields = ('perakakis_id', 'mouse_id', 'group', 'time', 'event', 'last_weight', 'last_day', 'baseline_weight')
    roster_fields = ('perakakis_id', 'experiment', 'age_weeks', 'dpi', 'diet')
    return {
        'studies': [{'name': study['name'], 'records': [
            {**{key: record[key] for key in record_fields if key in record}, 'strain': record.get('strain') or strain_for_id(record.get('perakakis_id'))}
            for record in study.get('records', [])]} for study in payload.get('studies', [])],
        'infection_roster': {'records': [
            {**{key: record[key] for key in roster_fields if key in record}, 'strain': record.get('strain') or strain_for_id(record.get('perakakis_id'))}
            for record in payload.get('infection_roster', {}).get('records', [])]},
    }

def fcs_allowed(user):
    # Explicit stable IDs; renaming an account never grants preview access.
    try: ids=json.loads((ROOT/'config/fcs_access.json').read_text()).get('user_ids',[])
    except (OSError,ValueError):return False
    return bool(user) and user['id'] in ids

def public_user(user):
    return {**user,'fcs_access':fcs_allowed(user)} if user else None

def visible_audit(rows,user):
    return rows if fcs_allowed(user) else [r for r in rows if not str(r.get('entity','')).startswith('fcs_')]

class Handler(BaseHTTPRequestHandler):
    def log_message(self,fmt,*args): pass
    def respond(self,status,data,ctype='application/json; charset=utf-8',cookie=None,download=None,embed_mouse=False):
        stream=data if hasattr(data,'read') else None
        body=None if stream else (dump(data).encode() if ctype.startswith('application/json') else data)
        length=os.fstat(stream.fileno()).st_size-stream.tell() if stream else len(body)
        self.send_response(status);self.send_header('Content-Type',ctype);self.send_header('Content-Length',str(length))
        self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','same-origin')
        ancestor = "'self'" if embed_mouse else "'none'"
        self.send_header('Content-Security-Policy',f"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; object-src 'none'; frame-ancestors {ancestor}; base-uri 'none'")
        if self.server.hosted:self.send_header('Strict-Transport-Security','max-age=31536000')
        if status==429:self.send_header('Retry-After','300')
        if cookie:self.send_header('Set-Cookie',cookie)
        if download:self.send_header('Content-Disposition',f'attachment; filename="{download}"')
        self.end_headers()
        if stream:
            while chunk:=stream.read(65536):self.wfile.write(chunk)
        else:self.wfile.write(body)
    def token(self):
        cookie=SimpleCookie()
        try:cookie.load(self.headers.get('Cookie',''));return cookie[self.server.session_cookie].value if self.server.session_cookie in cookie else ''
        except Exception:return ''
    def body(self):
        if not self.headers.get('Content-Type','').startswith('application/json'):raise Problem('A JSON request is required.',415)
        try:n=int(self.headers.get('Content-Length','0'))
        except ValueError:raise Problem('Invalid request length')
        path=urlparse(self.path).path
        limit=15*1024*1024 if path in ('/api/upload','/api/strategies/upload') else (16384 if (path in ('/api/login','/api/setup') or path.startswith('/api/lab-assistant/')) else 2*1024*1024)
        if n<=0 or n>limit:raise Problem('Check the request size.',413)
        try:d=json.loads(self.rfile.read(n))
        except Exception:raise Problem('Invalid JSON')
        if not isinstance(d,dict):raise Problem('A JSON object is required.')
        return d
    def dispatch(self):
        if self.server.allowed_networks and not any(ipaddress.ip_address(self.client_address[0]) in network for network in self.server.allowed_networks):raise Problem('Access is restricted to the permitted laboratory network.',403)
        store=self.server.store;path=unquote(urlparse(self.path).path)
        if path.startswith('/lab-assistant') or path.startswith('/api/lab-assistant'):
            if self.server.hosted or self.server.lab_assistant is None:
                raise Problem('Not available on this site.',404)
            if self.command == 'GET' and path.startswith('/lab-assistant'):
                assets = {'/lab-assistant/':'lab-assistant.html',
                          '/lab-assistant/style.css':'lab-assistant.css',
                          '/lab-assistant/app.js':'lab-assistant.js'}
                if path not in assets: raise Problem('Not found.',404)
                asset = ROOT/'static'/assets[path]
                return self.respond(200,asset.read_bytes(),mimetypes.guess_type(asset.name)[0]+'; charset=utf-8')
        if self.server.hosted and (path in ('/api/setup','/api/source/seed') or path.startswith('/api/fcs/')):
            raise Problem('Not available on this site.',404)
        if self.server.hosted:
            if self.command == 'GET' and path == '/hub/session':
                user = store.session(self.token())
                return self.respond(200, {'user': public_user(user), **portal_language(store, user['id'])})
            if self.command == 'POST' and path == '/hub/preferences':
                user = store.session(self.token())
                if not secrets.compare_digest(self.headers.get('X-CSRF-Token',''), user['csrf']):
                    raise Problem('Refresh the page to renew request authentication.',403)
                language = self.body().get('language')
                if language not in ('en','ko'):
                    raise Problem('Unsupported language.')
                return self.respond(200, portal_language(store, user['id'], language))
            if self.command == 'GET' and path == '/mouse/':
                store.session(self.token())
                page = (ROOT / 'static/index.html').read_text()
                assets = '<script src="/hub/bridge.js"></script><link rel="stylesheet" href="/hub/frame.css">'
                return self.respond(200, page.replace('<head>', '<head>' + assets, 1).encode(),
                                    'text/html; charset=utf-8', embed_mouse=True)
            if self.command == 'GET' and path in PORTAL_FILES:
                asset = ROOT / 'static' / PORTAL_FILES[path]
                return self.respond(200, asset.read_bytes(), mimetypes.guess_type(asset.name)[0])
        if self.command=='GET' and not path.startswith('/api/'):
            files={'/':'index.html','/app.js':'app.js','/data-browser.js':'data-browser.js','/masld.js':'masld.js','/correlation.js':'correlation.js','/correlation.css':'correlation.css','/i18n.js':'i18n.js','/study.js':'study.js','/chart.js':'chart.js','/style.css':'style.css','/fcs.js':'fcs.js','/strategies.js':'strategies.js','/tutorial.js':'tutorial.js','/survival.js':'survival.js','/mouse-cemetery.png':'mouse-cemetery.png'}
            if path not in files:raise Problem('Not found.',404)
            p=ROOT/'static'/files[path];return self.respond(200,p.read_bytes(),mimetypes.guess_type(p.name)[0]+('' if p.suffix=='.png' else '; charset=utf-8'))
        if self.command=='GET' and path=='/api/me':
            with store.db() as c:setup=c.execute('SELECT count(*) FROM users').fetchone()[0]==0
            try:u=store.session(self.token())
            except Problem:u=None
            return self.respond(200,{'build_version':self.server.build_version,'user':public_user(u),'setup_required':setup,'local_setup_allowed':not self.server.hosted and self.client_address[0] in ('127.0.0.1','::1')})
        if self.command=='POST' and path in ('/api/login','/api/setup'):
            d=self.body()
            ticket, log_block = self.server.login_limiter.begin(
                client_ip(self.client_address[0], self.headers, self.server.hosted), d.get('username'))
            if ticket is None:
                if log_block: store.record_login(d.get('username'),'blocked')
                raise Problem('Please wait five minutes before trying to log in again.',429)
            success=False
            try:
                if path=='/api/setup':
                    if self.client_address[0] not in ('127.0.0.1','::1'):raise Problem('Set up the first administrator on the server computer.',403)
                    store.create_user(d.get('username'),d.get('password'),'admin',setup=True)
                token,user=store.login(d.get('username'),d.get('password'))
                success=True
            finally:
                self.server.login_limiter.finish(ticket,success)
            secure='; Secure' if self.server.secure else ''
            return self.respond(200,public_user(user),cookie=f'{self.server.session_cookie}={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=43200{secure}')
        user=store.session(self.token())
        job_route=re.fullmatch(r'/api/masld/review-jobs/([A-Za-z0-9_-]+)(/result)?',path)
        if self.command=='GET' and job_route:
            if job_route[2]:
                with self.server.masld_jobs.result(job_route[1],user['id']) as result:return self.respond(200,result)
            return self.respond(200,self.server.masld_jobs.status(job_route[1],user['id']))
        if path.startswith('/api/fcs/') and not fcs_allowed(user):raise Problem('FCS Explorer is currently available to QA accounts only.',403)
        if self.command!='GET':
            if not secrets.compare_digest(self.headers.get('X-CSRF-Token',''),user['csrf']):raise Problem('Refresh the page to renew request authentication.',403)
            if self.command=='POST' and path=='/api/masld/review-jobs':
                return self.respond(202,self.server.masld_jobs.start(self.body().get('upload_ids'),user['id']))
            if self.command=='POST' and path.startswith('/api/fcs/chunks/'):
                if self.headers.get('Content-Type')!='application/octet-stream':raise Problem('Binary upload required.',415)
                length=int(self.headers.get('Content-Length','0'))
                from scripts.fcs.fcs_storage import CHUNK
                if not 0<length<=CHUNK:raise Problem('Invalid upload chunk size.',413)
                body=self.rfile.read(length)
                if len(body)!=length:raise Problem('Incomplete upload chunk.',400)
                offset=int(parse_qs(urlparse(self.path).query).get('offset',['-1'])[0])
                return self.respond(200,self.server.fcs.append(path.rsplit('/',1)[1],user['id'],offset,body))
            if self.command=='POST' and path in ('/api/upload','/api/preview','/api/import/review','/api/import','/api/strategies/upload','/api/masld/review','/api/masld/import'):
                if not self.server.import_slot.acquire(blocking=False):
                    raise Problem('Another import is being processed. Please try again shortly.',503)
                try:
                    d=self.body()
                    if path=='/api/strategies/upload':
                        import base64,binascii
                        with store.db() as c:self.server.strategies.admin(c,user['id'])
                        try:raw=base64.b64decode(d.get('content',''),validate=True)
                        except (ValueError,TypeError,binascii.Error):raise Problem('Invalid workbook content.')
                        return self.respond(201,self.server.strategies.ingest(d.get('filename',''),raw,user['id']))
                    if path=='/api/upload':return self.respond(201,store.stage(d.get('filename'),d.get('content'),user['id'],d.get('kind')))
                    if path=='/api/masld/review':
                        from scripts.imports.masld import review
                        return self.respond(200,review(store,d.get('upload_ids'),user['id']))
                    if path=='/api/masld/import':
                        from scripts.imports.masld import commit
                        return self.respond(201,commit(store,d.get('upload_ids'),user['id'],d.get('review_token'),d.get('reason'),d.get('acknowledge_held') is True))
                    if path=='/api/preview':return self.respond(200,store.preview(d.get('upload_id'),user['id'],d.get('sheet')))
                    if path=='/api/import/review':return self.respond(200,store.review_import(d.get('upload_id'),d.get('mapping',{}),user['id']))
                    return self.respond(201,store.commit_import(d.get('upload_id'),d.get('mapping',{}),user['id'],d.get('reason'),review_token=d.get('review_token'),require_review=True))
                finally:self.server.import_slot.release()
            d=self.body()
        if path.startswith('/api/lab-assistant/'):
            catalog = self.server.lab_assistant
            if self.command == 'GET' and path == '/api/lab-assistant/catalog':
                return self.respond(200,catalog.metadata())
            if self.command == 'GET' and path.startswith('/api/lab-assistant/evidence/'):
                return self.respond(200,catalog.evidence(path.removeprefix('/api/lab-assistant/evidence/')))
            if self.command == 'POST' and path == '/api/lab-assistant/search':
                return self.respond(200,catalog.search(d))
            raise Problem('Not found.',404)
        if self.command=='GET':
            if path=='/api/survival':
                source=store.storage_path.parent/'survival'/'infection.json'
                return self.respond(200,public_survival(json.loads(source.read_text()) if source.exists() else {'studies':[]}))
            if path=='/api/strategies':return self.respond(200,self.server.strategies.catalog(user,parse_qs(urlparse(self.path).query).get('review',['0'])[0]=='1'))
            if path.startswith('/api/strategies/'):
                parts=path.split('/')
                if len(parts)!=5 or parts[4] not in ('preview','original','workbook'):raise Problem('Not found.',404)
                body,mime,download=self.server.strategies.source(parts[3],user,parts[4]);return self.respond(200,body,mime,download=download)
            if path=='/api/experiments':
                from scripts.app.experiments import workspace
                return self.respond(200,workspace(store,parse_qs(urlparse(self.path).query).get('experiment',[''])[0],fcs_allowed(user)))
            if path.startswith('/api/fcs/workspace-files/'):return self.respond(200,self.server.fcs.workspace_files(path.rsplit('/',1)[1]))
            if path=='/api/fcs/library':return self.respond(200,self.server.fcs.catalog())
            if path.startswith('/api/fcs/transfers/'):return self.respond(200,self.server.fcs.transfer(path.rsplit('/',1)[1],user['id']))
            if path.startswith('/api/fcs/runs/'):return self.respond(200,self.server.fcs.run(path.rsplit('/',1)[1]))
            if path.startswith('/api/fcs/source/'):
                info,source=self.server.fcs.source(path.rsplit('/',1)[1])
                self.send_response(200);self.send_header('Content-Type','application/octet-stream');self.send_header('Content-Length',str(info['size']))
                self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff')
                self.send_header('Content-Disposition',"attachment; filename*=UTF-8''"+quote(info['filename'],safe=''));self.end_headers()
                with source.open('rb') as f:
                    import shutil
                    shutil.copyfileobj(f,self.wfile,1024*1024)
                return
            if path=='/api/correlation/catalog':
                from scripts.statistics.correlation import dataset
                source=store.storage_path.parent/'survival'/'infection.json'
                catalog,_=dataset(store.snapshot(),json.loads(source.read_text()) if source.exists() else {})
                return self.respond(200,catalog)
            if path=='/api/state':return self.respond(200,{**store.snapshot(),'build_version':self.server.build_version})
            if path=='/api/audit':return self.respond(200,visible_audit(store.audit(),user))
            if path=='/api/export':
                bundle=store.snapshot(include_audit=True);bundle['schema_version']=3
                if not self.server.hosted:
                    with store.db() as c:
                        bundle['fcs_files']=[dict(r) for r in c.execute('SELECT * FROM fcs_files')]
                        bundle['fcs_runs']=[dict(r) for r in c.execute('SELECT * FROM fcs_runs')]
                    if not fcs_allowed(user):
                        bundle.pop('fcs_files',None);bundle.pop('fcs_runs',None);bundle['audit']=visible_audit(bundle['audit'],user)
                    bundle['fcs_note']='Manifest only: original FCS/WSP bytes are available through authenticated original-file downloads and full backup bundles.'
                else:
                    bundle['audit']=visible_audit(bundle['audit'],user)
                return self.respond(200,bundle,download='mouse-lab-data.json')
            if path=='/api/login-history':
                try:before=int(parse_qs(urlparse(self.path).query).get('before',['0'])[0])
                except ValueError:raise Problem('Invalid history cursor')
                if before<0:raise Problem('Invalid history cursor')
                return self.respond(200,store.login_history(user['id'],before))
            if path=='/api/users':
                if user['role']!='admin':raise Problem('Only administrators can view this.',403)
                users=store.list_users()
                return self.respond(200,users)
            if path=='/api/source/seed':return self.respond(200,(ROOT/'archives/seed/Mouse-info.xlsx').read_bytes(),'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',download='Mouse-info.xlsx')
            if path.startswith('/api/source/'):
                uid=path.rsplit('/',1)[1]
                with store.db() as c:u=c.execute("SELECT original,filename FROM uploads WHERE id=? AND (status='committed' OR owner=?)",(uid,user['id'])).fetchone()
                if not u:raise Problem('File not found.',404)
                ext=Path(u['filename']).suffix.lower()
                if ext not in ('.xlsx','.xls','.csv'):ext='.bin'
                return self.respond(200,u['original'],'application/octet-stream',download='source-'+uid+ext)
        if self.command=='POST':
            if path=='/api/strategies/extract':
                with store.db() as c:
                    self.server.strategies.admin(c,user['id'])
                    source=c.execute("SELECT filename,original FROM uploads WHERE id=? AND status='committed'",(str(d.get('upload_id','')),)).fetchone()
                if not source:raise Problem('Committed workbook not found.',404)
                if not self.server.import_slot.acquire(blocking=False):raise Problem('Another import is running.',503)
                try:return self.respond(201,self.server.strategies.ingest(source['filename'],source['original'],user['id']))
                finally:self.server.import_slot.release()
            if path.startswith('/api/strategies/'):
                return self.respond(200,self.server.strategies.review(path.rsplit('/',1)[1],d,user))
            if path=='/api/fcs/experiment-link':
                from scripts.app.experiments import link_file
                return self.respond(200,link_file(store,d,user['id']))
            if path=='/api/fcs/transfers':return self.respond(201,self.server.fcs.begin(d,user['id']))
            if path=='/api/fcs/finish':return self.respond(200,self.server.fcs.finish(d.get('id'),user['id']))
            if path=='/api/fcs/export':return self.respond(201,self.server.fcs.export_workspace(d.get('id'),user['id']))
            if path=='/api/fcs/link-reference':return self.respond(201,self.server.fcs.link_reference(d,user['id']))
            if path=='/api/fcs/import-reference':return self.respond(201,self.server.fcs.import_reference(d,user['id']))
            if path=='/api/fcs/edit':return self.respond(202,self.server.fcs.edit(d,user['id']))
            if path=='/api/fcs/combine':return self.respond(202,self.server.fcs.combine(d,user['id']))
            if path=='/api/fcs/analyze':return self.respond(202,self.server.fcs.queue(d,user['id']))
            if path=='/api/fcs/plot':return self.respond(200,self.server.fcs.plot(d.get('id'),d))
            if path=='/api/account/password':
                with self.server.rate_lock:
                    now=time.time();key=('password',user['id'])
                    attempts=[t for t in self.server.attempts.get(key,[]) if now-t<300]
                    if len(attempts)>=5:raise Problem('Too many password change attempts. Try again in five minutes.',429)
                    self.server.attempts[key]=attempts+[now]
                result=store.change_password(user['id'],d.get('current_password'),d.get('new_password'))
                return self.respond(200,result,cookie=f'{self.server.session_cookie}=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0')
            if path=='/api/correlation/analyze':
                from scripts.statistics.correlation import dataset,analyze
                source=store.storage_path.parent/'survival'/'infection.json'
                catalog,values=dataset(store.snapshot(),json.loads(source.read_text()) if source.exists() else {})
                return self.respond(200,analyze(catalog,values,d,Problem))
            if path=='/api/analyze':
                from scripts.statistics.statistical import analyze_board
                return self.respond(200,analyze_board(store.snapshot(),d,Problem))
            if path=='/api/mice/inclusion':return self.respond(200,store.set_sample_inclusion(d,user['id']))
            if path=='/api/logout':
                import hashlib
                with store.db() as c:c.execute('DELETE FROM sessions WHERE token=?',(hashlib.sha256(self.token().encode()).hexdigest(),))
                return self.respond(200,{'ok':True},cookie=f'{self.server.session_cookie}=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0')
            if path=='/api/login-history':
                try:before=int(parse_qs(urlparse(self.path).query).get('before',['0'])[0])
                except ValueError:raise Problem('Invalid history cursor')
                if before<0:raise Problem('Invalid history cursor')
                return self.respond(200,store.login_history(user['id'],before))
            if path=='/api/users':return self.respond(201,store.create_user(d.get('username'),d.get('password'),d.get('role','editor'),user['id']))
            if path=='/api/import/remove':
                return self.respond(200,store.archive_upload(d.get('upload_id'),user['id'],d.get('reason')))
            if path=='/api/presets':return self.respond(200,store.preset(d,user['id']))
        if self.command=='PATCH':
            if path=='/api/account':return self.respond(200,store.rename_user(user['id'],d.get('username'),d.get('expected_username'),user['id']))
            if path.startswith('/api/users/') and path.endswith('/access'):
                return self.respond(200,store.set_user_access(int(path.split('/')[-2]),d.get('disabled'),d.get('expected_disabled'),user['id'],d.get('reason')))
            if path.startswith('/api/users/'):return self.respond(200,store.rename_user(int(path.rsplit('/',1)[1]),d.get('username'),d.get('expected_username'),user['id']))
            if path.startswith('/api/measurements/'):return self.respond(200,store.edit_measurement(int(path.rsplit('/',1)[1]),d,user['id']))
            if path.startswith('/api/mice/'):return self.respond(200,store.edit_mouse(path.rsplit('/',1)[1],d,user['id']))
        raise Problem('Not found.',404)
    def handle_request(self):
        self.connection.settimeout(30)
        try:self.dispatch()
        except Problem as e:self.respond(e.status,{'error':e.message})
        except sqlite3.OperationalError as e:self.respond(503,{'error':'The database is busy. Please retry your changes.'})
        except (ValueError,TypeError,KeyError) as e:self.respond(400,{'error':'Check the request format.'})
        except (BrokenPipeError,ConnectionResetError):pass
        except Exception:traceback.print_exc();self.respond(500,{'error':'An error occurred while processing the request.'})
    do_GET=handle_request;do_POST=handle_request;do_PATCH=handle_request

class BoundedHTTPServer(ThreadingHTTPServer):
    def server_close(self):
        super().server_close()
        if hasattr(self,'masld_jobs'):self.masld_jobs.close()

    def __init__(self,*args,**kwargs):
        self.request_slots=threading.BoundedSemaphore(8)
        super().__init__(*args,**kwargs)

    def process_request(self,request,address):
        if not self.request_slots.acquire(blocking=False):
            try:
                request.settimeout(1)
                body=b'{"error":"Server is busy. Please try again shortly."}'
                request.sendall(b'HTTP/1.0 503 Service Unavailable\r\nContent-Type: application/json\r\nCache-Control: no-store\r\nConnection: close\r\nRetry-After: 5\r\nContent-Length: '+str(len(body)).encode()+b'\r\n\r\n'+body)
            except OSError:pass
            finally:self.shutdown_request(request)
            return
        try:super().process_request(request,address)
        except Exception:
            self.request_slots.release()
            raise

    def process_request_thread(self,request,address):
        try:super().process_request_thread(request,address)
        finally:self.request_slots.release()

class IPv6Server(BoundedHTTPServer):
    address_family = socket.AF_INET6

def make_server(host,port,db,secure=False,allowed_networks=(),*,hosted=False,lab_assistant_catalog=None):
    lab_assistant = None
    if lab_assistant_catalog is not None:
        if hosted or host not in ('127.0.0.1', '::1', 'localhost'):
            raise ValueError('Lab Assistant preview requires a local loopback server.')
        from scripts.app.lab_assistant import Catalog
        lab_assistant = Catalog(lab_assistant_catalog)
    server_class = IPv6Server if ':' in host else BoundedHTTPServer
    server=server_class((host,port),Handler);server.daemon_threads=True
    server.hosted = hosted
    server.lab_assistant = lab_assistant
    server.session_cookie = 'lab_preview_session' if lab_assistant is not None else 'lab_session'
    server.build_version = build_version()
    server.allowed_networks=tuple(ipaddress.ip_network(n,strict=True) for n in allowed_networks)
    server.secure=secure;server.attempts={};server.rate_lock=threading.Lock()
    server.login_limiter=LoginLimiter();server.import_slot=threading.BoundedSemaphore(1)
    if hosted:
        server.store = Store(db, existing_only=True)
        from scripts.imports.masld_jobs import ReviewJobs
        server.masld_jobs=ReviewJobs(server.store,server.import_slot)
        from scripts.app.strategies import StrategyLibrary
        server.strategies=StrategyLibrary(server.store)
        return server
    seed = ROOT/'archives/seed/roster.json'
    server.store=Store(db, seed if seed.is_file() else None)
    from scripts.imports.masld_jobs import ReviewJobs
    server.masld_jobs=ReviewJobs(server.store,server.import_slot)
    from scripts.app.strategies import StrategyLibrary
    server.strategies=StrategyLibrary(server.store)
    from scripts.fcs.fcs_storage import FCSLibrary
    server.fcs=FCSLibrary(server.store)
    original_close=server.server_close
    def close():
        server.fcs.stop.set();server.fcs.wake.set();server.fcs.thread.join(timeout=2);original_close()
    server.server_close=close
    return server
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--host',default='127.0.0.1');p.add_argument('--port',type=int,default=8000);p.add_argument('--db',default=str(ROOT/'data/lab.sqlite'));p.add_argument('--secure-cookie',action='store_true');p.add_argument('--allow-network',action='append',default=[],type=lambda n:str(ipaddress.ip_network(n,strict=True)));p.add_argument('--alwaysdata',action='store_true');p.add_argument('--lab-assistant-catalog',type=Path);args=p.parse_args()
    if args.alwaysdata:
        if args.lab_assistant_catalog: p.error('Lab Assistant is local-preview only.')
        os.umask(0o077)
        args.host, args.port = os.environ['IP'], int(os.environ['PORT'])
        server = make_server(args.host, args.port, Path.home()/'mouse-sanctuary/data/lab.sqlite', secure=True, hosted=True)
    else:
        server=make_server(args.host,args.port,args.db,args.secure_cookie,args.allow_network,lab_assistant_catalog=args.lab_assistant_catalog)
    print(f'Mouse Sanctuary: http://{args.host}:{args.port}',flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:server.server_close()
