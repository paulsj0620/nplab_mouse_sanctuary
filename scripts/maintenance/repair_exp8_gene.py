"""Normalize the confirmed Exp8 Ilb1 label, preserving source and audit. Dry run by default."""
import argparse
import hashlib
import io
import json
import secrets
from pathlib import Path

import openpyxl
from scripts.app.service import Store, Problem, dump, metric_identity
from scripts.imports.polish_masld import extract, EXP8_CONFIRMED_SHA256, EXP8_GENE_REASON

SHEET = 'Liver Histology and genes'


def plan(store, c, uid):
    upload = c.execute('SELECT * FROM uploads WHERE id=?', (uid,)).fetchone()
    if (not upload or upload['filename'] != 'Exp 8.xlsx'
            or upload['sha256'] != EXP8_CONFIRMED_SHA256
            or hashlib.sha256(upload['original']).hexdigest() != EXP8_CONFIRMED_SHA256):
        raise Problem('The confirmed immutable Exp8 source is required.')
    mapping = json.loads(upload['mapping'] or '{}')
    if mapping.get('consolidated'):
        raise Problem('Expected the original experiment upload provenance.')
    metrics = {}
    for name in ('Ilb1', 'Il1b'):
        meta = dict(name=name, unit='fold change', organ='Liver', gate='', parent_gate='', denominator='')
        metric = c.execute('SELECT * FROM metrics WHERE identity=?', (metric_identity(meta, {}),)).fetchone()
        if metric and any(metric[k] != v for k, v in meta.items()):
            raise Problem('Metric definition differs from its identity.')
        metrics[name] = dict(metric) if metric else None
    if not metrics['Il1b']:
        raise Problem('Existing canonical Liver Il1b (fold change) metric required.')
    roster = {r['mouse_id']: dict(r) for r in c.execute('SELECT * FROM mice')}
    book = openpyxl.load_workbook(io.BytesIO(upload['original']))
    cached = openpyxl.load_workbook(io.BytesIO(upload['original']), data_only=True)
    try:
        data = extract({upload['filename']: book}, {upload['filename']: cached}, roster,
                       [{'file': upload['filename'], 'sha256': upload['sha256']}], archive_cells=False)
    finally:
        book.close()
        cached.close()
    records = [r for r in data['measurements'] if r.get('gene_symbol_correction')]
    if not records or any(r['source_sheet'] != SHEET or r['review_reason'] for r in records):
        raise Problem('Confirmed gene source records are absent or require review.')
    old = metrics['Ilb1']
    rows = [dict(r) for r in c.execute('SELECT * FROM measurements WHERE metric_id=? ORDER BY id',
                                     (old['id'],))] if old else []
    history = mapping.get('gene_symbol_correction_history', [])
    if not old:
        if not history or history[-1].get('correction') != EXP8_GENE_REASON:
            raise Problem('Old metric absent without a recorded correction.')
        entries = history[-1]['records']
        if len(entries) != len(records):
            raise Problem('Correction history is incomplete.')
        for entry in entries:
            row = c.execute('SELECT * FROM measurements WHERE id=?', (entry['id'],)).fetchone()
            if not row or dict(row) != entry['after']:
                raise Problem('Previously corrected record has changed; review required.')
        return {'rows': [], 'metrics': metrics, 'token': 'already-applied'}, upload
    if len(rows) != len(records):
        raise Problem('Stored/source record counts differ; nothing saved.')
    by_cell = {r['source_cell']: r for r in records}
    if len(by_cell) != len(records):
        raise Problem('Duplicate source cells require review.')
    planned = []
    for row in rows:
        sources = mapping.get('provenance', {}).get(str(row['id']), {}).get('sources', [])
        if len(sources) != 1:
            raise Problem('Each record must have one original source cell.')
        source = sources[0]
        record = by_cell.pop(source.get('source_cell'), None)
        if (not record or source.get('source_sheet') != SHEET or source.get('source_header') != 'Ilb1'
                or source.get('source_file') != upload['filename'] or source.get('upload_id') != uid
                or row['upload_id'] != uid or row['version'] != 1
                or roster.get(row['mouse_id'], {}).get('experiment') != 'Exp8'
                or row['source_row'] != int(record['source_cell'][1:])
                or any(row[k] != record[k] for k in ('mouse_id', 'value', 'missing_reason', 'timepoint', 'replicate'))
                or source.get('raw_value') != record['raw_value']):
            raise Problem('Stored record differs from confirmed source or was edited; nothing saved.')
        collision = c.execute('SELECT id FROM measurements WHERE mouse_id=? AND metric_id=? AND timepoint=? AND replicate=?',
                             (row['mouse_id'], metrics['Il1b']['id'], row['timepoint'], row['replicate'])).fetchone()
        if collision:
            raise Problem('A canonical observation already exists; no merge or overwrite performed.')
        planned.append({'before': row, 'source': source, 'correction': record['gene_symbol_correction']})
    token = hashlib.sha256(dump({'rows': planned, 'metrics': metrics, 'mapping': mapping}).encode()).hexdigest()
    return {'rows': planned, 'metrics': metrics, 'token': token}, upload


def apply(store, uid, expected_count, expected_token, reason):
    with store.db() as c:
        c.execute('BEGIN IMMEDIATE')
        report, upload = plan(store, c, uid)
        if len(report['rows']) != expected_count or report['token'] != expected_token:
            raise Problem('Plan changed; run dry review again.')
        if not report['rows']:
            return {'updated': 0, 'already_applied': True}
        actor = upload['owner']
        user = c.execute('SELECT role FROM users WHERE id=?', (actor,)).fetchone()
        if not user or user['role'] not in ('editor', 'admin') or store.access_disabled(c, actor):
            raise Problem('Source owner cannot edit data.')
        old, canonical = report['metrics']['Ilb1'], report['metrics']['Il1b']
        ids = {e['before']['id'] for e in report['rows']}
        # Fingerprints stay on the server; no research records are exported.
        def fingerprint(query, args=()):
            rows = [[hashlib.sha256(v).hexdigest() if isinstance(v, bytes) else v for v in r]
                    for r in c.execute(query, args)]
            return hashlib.sha256(dump(rows).encode()).hexdigest()
        preserved_queries = [
            ('SELECT * FROM mice ORDER BY mouse_id', ()),
            ('SELECT * FROM users ORDER BY id', ()),
            ('SELECT * FROM metrics WHERE id!=? ORDER BY id', (old['id'],)),
            ('SELECT * FROM uploads WHERE id!=? ORDER BY id', (uid,)),
            ('SELECT * FROM measurements WHERE id NOT IN (' + ','.join('?' for _ in ids) + ') ORDER BY id', tuple(sorted(ids))),
        ]
        preserved = [fingerprint(*q) for q in preserved_queries]
        mapping = json.loads(upload['mapping'])
        changes = []
        for entry in report['rows']:
            before = entry['before']
            rid = before['id']
            c.execute('UPDATE measurements SET metric_id=?,version=version+1 WHERE id=?', (canonical['id'], rid))
            after = dict(c.execute('SELECT * FROM measurements WHERE id=?', (rid,)).fetchone())
            expected = {**before, 'metric_id': canonical['id'], 'version': before['version'] + 1}
            if after != expected:
                raise Problem('Measurement preservation failed.')
            source = mapping['provenance'][str(rid)]['sources'][0]
            source['gene_symbol_correction'] = entry['correction']
            store.event(c, actor, 'update', 'measurement', rid,
                        {**before, 'metric_name': 'Ilb1', 'sources': [entry['source']]},
                        {**after, 'metric_name': 'Il1b', 'sources': [source]}, reason)
            changes.append({'id': rid, 'source_cell': source['source_cell'], 'after': after})
        specs_changed = 0
        for spec in mapping.get('measurements', []):
            if spec.get('name') == 'Ilb1' and spec.get('organ') == 'Liver' and spec.get('unit') == 'fold change':
                spec.update(name='Il1b', gene_symbol_correction=report['rows'][0]['correction'])
                specs_changed += 1
        correction_history = {'correction': EXP8_GENE_REASON, 'reason': reason, 'original_symbol': 'Ilb1',
                              'canonical_symbol': 'Il1b', 'source_header_cell': 'N8', 'source_sha256': upload['sha256'],
                              'old_metric': old, 'canonical_metric_id': canonical['id'], 'records': changes}
        mapping.setdefault('gene_symbol_correction_history', []).append(correction_history)
        c.execute('UPDATE uploads SET mapping=? WHERE id=?', (dump(mapping), uid))
        c.execute('DELETE FROM metrics WHERE id=?', (old['id'],))
        store.event(c, actor, 'delete', 'metric', old['id'], old,
                    {'canonical_metric_id': canonical['id'], 'canonical_name': 'Il1b'}, reason)
        store.event(c, actor, 'update', 'upload', uid, {'sha256': upload['sha256'], 'original_symbol': 'Ilb1'},
                    {'sha256': upload['sha256'], 'gene_symbol_correction': correction_history, 'specs_updated': specs_changed}, reason)
        if [fingerprint(*q) for q in preserved_queries] != preserved:
            raise Problem('Unrelated data preservation failed.')
        current = dict(c.execute('SELECT * FROM uploads WHERE id=?', (uid,)).fetchone())
        if {k: v for k, v in current.items() if k != 'mapping'} != {k: v for k, v in dict(upload).items() if k != 'mapping'}:
            raise Problem('Original upload changed.')
        if c.execute('PRAGMA foreign_key_check').fetchone():
            raise Problem('Foreign key check failed.')
        return {'updated': len(changes), 'missing_preserved': sum(e['before']['value'] is None for e in report['rows']),
                'original_preserved': True, 'audit_events': len(changes) + 2}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--db', required=True)
    p.add_argument('--upload-id', required=True)
    p.add_argument('--apply', action='store_true')
    p.add_argument('--expected-count', type=int)
    p.add_argument('--expected-token')
    p.add_argument('--reason')
    args = p.parse_args()
    if args.apply and (args.expected_count is None or not args.expected_token or not args.reason):
        p.error('Apply requires the reviewed count, token and reason.')
    store = object.__new__(Store)
    store.path = Path(args.db).resolve().as_uri() + ('?mode=rw' if args.apply else '?mode=ro')
    store.existing_only = True
    store.import_review_secret = secrets.token_bytes(32)
    with store.db() as c:
        c.execute('BEGIN')
        report, _ = plan(store, c, args.upload_id)
        print(json.dumps({'count': len(report['rows']), 'missing': sum(e['before']['value'] is None for e in report['rows']),
                          'plan_token': report['token']}))
    if args.apply:
        print(json.dumps(apply(store, args.upload_id, args.expected_count, args.expected_token, args.reason)))


if __name__ == '__main__':
    main()
