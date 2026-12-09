"""User-confirmed Perakakis ID rule, 2026-12-09; HH identifiers are not numbers."""
import re

def strain_for_id(mouse_id):
    value=str(mouse_id or '').strip()
    if not re.fullmatch(r'[0-9]+',value) or int(value)<1:return ''
    return 'Foxp3 YFP-cre' if int(value)<=183 else 'C57BL/6'


def migrate_strains(store):
    with store.db() as c:
        c.execute('BEGIN IMMEDIATE')
        if 'strain' in {r['name'] for r in c.execute('PRAGMA table_info(mice)')}:return
        c.execute("ALTER TABLE mice ADD COLUMN strain TEXT NOT NULL DEFAULT ''")
        changed={}
        for row in c.execute('SELECT mouse_id FROM mice').fetchall():
            value=strain_for_id(row['mouse_id'])
            if value:
                c.execute('UPDATE mice SET strain=?,version=version+1 WHERE mouse_id=?',(value,row['mouse_id']))
                changed[row['mouse_id']]=value
        store.event(c,None,'metadata_migration','mouse_strain','2026-12-09',None,
                    {'rule':'Perakakis ID 1–183: Foxp3 YFP-cre; >183: C57BL/6','mice':changed},
                    'User-confirmed mouse strain assignment, 2026-12-09; non-numeric IDs remain unspecified.')
