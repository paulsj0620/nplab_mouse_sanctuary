"""Bounded, owner-scoped background previews with disk-backed JSON results."""
import gc
import json
import secrets
import tempfile
import threading
import time
from pathlib import Path
from scripts.app.service import Problem
from scripts.imports.masld import authorize, get_uploads, review


class ReviewJobs:
    def __init__(self,store,slot):
        self.store,self.slot=store,slot
        self.lock=threading.Lock();self.jobs={}
        self.directory=tempfile.TemporaryDirectory(prefix='masld-reviews-')
        self.ttl=1800;self.limit=4
        self.closed=False

    def close(self):
        with self.lock:
            self.closed=True
            if not any(j['status']=='running' for j in self.jobs.values()):self.directory.cleanup()

    def start(self,ids,actor):
        with self.store.db() as c:get_uploads(self.store,c,ids,actor)
        if not self.slot.acquire(blocking=False):raise Problem('Another import is being processed. Please try again shortly.',503)
        try:
            with self.lock:
                if self.closed:raise Problem('Server is restarting. Please retry.',503)
                now=time.monotonic()
                for jid,j in list(self.jobs.items()):
                    if j['status']!='running' and (now-j['created']>self.ttl or j['actor']==actor):
                        Path(j['path']).unlink(missing_ok=True);del self.jobs[jid]
                if len(self.jobs)>=self.limit:raise Problem('Preview capacity is busy. Please try again later.',503)
                jid=secrets.token_urlsafe(24)
                job={'actor':actor,'created':now,'status':'running','path':str(Path(self.directory.name)/(jid+'.json'))}
                self.jobs[jid]=job
            worker=threading.Thread(target=self._run,args=(jid,list(ids),actor),daemon=True);worker.start()
            return {'job_id':jid,'status':'running'}
        except Exception:
            self.slot.release();raise

    def _run(self,jid,ids,actor):
        report=None
        try:
            report=review(self.store,ids,actor)
            with self.lock:path=self.jobs[jid]['path']
            # Never materialize a second 20+ MB JSON string/encoded body.
            with open(path,'w',encoding='utf-8') as f:json.dump(report,f,ensure_ascii=False,allow_nan=False)
            with self.lock:self.jobs[jid]['status']='done'
        except Exception as e:
            with self.lock:
                job=self.jobs[jid];Path(job['path']).unlink(missing_ok=True)
                job.update(status='failed',error=e.message if isinstance(e,Problem) else 'Workbook analysis failed. Please retry the preview.',error_status=e.status if isinstance(e,Problem) else 500)
        finally:
            report=None;gc.collect()
            with self.lock:
                if self.closed:self.directory.cleanup()
            self.slot.release()

    def _owned(self,jid,actor):
        with self.store.db() as c:authorize(self.store,c,actor)
        job=self.jobs.get(jid)
        if not job or job['actor']!=actor:raise Problem('Preview not found. Run the preview again.',404)
        if time.monotonic()-job['created']>self.ttl:raise Problem('Preview expired. Run the preview again.',410)
        return job

    def status(self,jid,actor):
        with self.lock:
            j=self._owned(jid,actor)
            return {'job_id':jid,'status':j['status'],**({'error':j['error'],'error_status':j['error_status']} if j['status']=='failed' else {})}

    def result(self,jid,actor):
        with self.lock:
            j=self._owned(jid,actor)
            if j['status']!='done':raise Problem('Preview is not ready.',409)
            return open(j['path'],'rb')
