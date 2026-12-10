from hashlib import sha256
import json
from pathlib import Path
import sqlite3

from .store import DDL, deskfile


def ledger(path, after=0, limit=40):
    if not 0 <= after or not 1 <= limit <= 100:
        raise ValueError('invalid activity page')
    con = sqlite3.connect(path)
    try:
        con.executescript(DDL)
        rows = list(con.execute('SELECT sequence, action, changes, checksum FROM activity WHERE sequence > ? '
                                'ORDER BY sequence LIMIT ?', (after, limit)))
    finally:
        con.close()
    output = []
    for position, action, content, checksum in rows:
        if sha256((action + '\n' + content).encode()).hexdigest() != checksum:
            raise OSError(f'activity entry {position} checksum mismatch')
        output.append({'sequence': position, 'action': action, 'changed': json.loads(content)})
    return output


def export_copy(path, target):
    destination = Path(target)
    with deskfile(path):
        pass
    with destination.open('xb'):
        pass
    source, result = None, None
    try:
        source = sqlite3.connect(path)
        result = sqlite3.connect(destination)
        source.backup(result)
        with deskfile(destination) as contents:
            return {'areas': {name: len(values) for name, values in contents.items()}}
    except BaseException:
        destination.unlink()
        raise
    finally:
        if result:
            result.close()
        if source:
            source.close()


def entries_for(path, area, name):
    from .store import PARTS
    if area not in PARTS or not isinstance(name, str) or not name:
        raise ValueError('entry history needs an area and record name')
    found, cursor = [], 0
    while True:
        page = ledger(path, cursor, 100)
        if not page:
            break
        for event in page:
            if name in event['changed'].get(area, []):
                found.append({'sequence': event['sequence'], 'action': event['action']})
        cursor = page[-1]['sequence']
    return {'area': area, 'record': name, 'entries': found, 'checked_through': cursor}


def activity_totals(path):
    from collections import Counter
    ledger(path, limit=1)
    database = sqlite3.connect(path)
    try:
        rows = database.execute('SELECT sequence, action, changes, checksum FROM activity ORDER BY sequence').fetchall()
    finally:
        database.close()
    written = Counter()
    verbs = Counter()
    for sequence, action, changed, checksum in rows:
        expected = sha256((action + '\n' + changed).encode()).hexdigest()
        if expected != checksum:
            raise OSError(f'activity entry {sequence} checksum mismatch')
        verbs[action] += 1
        for area, names in json.loads(changed).items():
            written[area] += len(names)
    return {'commits': len(rows), 'forms': dict(sorted(verbs.items())), 'writes_by_area': dict(sorted(written.items()))}
