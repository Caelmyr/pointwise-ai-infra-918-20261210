from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import sqlite3


PARTS = ('spools', 'maps', 'readings', 'orders', 'patterns', 'offcuts', 'receipts', 'pickups', 'counts')
DDL = '''
CREATE TABLE IF NOT EXISTS entries (area TEXT NOT NULL, name TEXT NOT NULL, value TEXT NOT NULL, PRIMARY KEY(area,name));
CREATE TABLE IF NOT EXISTS activity (sequence INTEGER PRIMARY KEY, action TEXT NOT NULL, changes TEXT NOT NULL, checksum TEXT NOT NULL);
'''


def stable(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def load(current):
    state = {part: {} for part in PARTS}
    raw = {}
    for area, name, data in current.execute('SELECT area, name, value FROM entries'):
        if area not in state:
            raise OSError('unknown on-disk stockroom section')
        try:
            record = json.loads(data)
        except ValueError as issue:
            raise OSError('could not read stockroom record') from issue
        if not isinstance(record, dict):
            raise OSError('stockroom records require named fields')
        state[area][name] = record
        raw[(area, name)] = data
    return state, raw


def apply(current, action, state, original):
    altered = {}
    written = set()
    for partition, rows in state.items():
        for key, value in rows.items():
            location = (partition, key)
            written.add(location)
            data = stable(value)
            if original.get(location) != data:
                current.execute('INSERT INTO entries VALUES (?,?,?) ON CONFLICT(area,name) DO UPDATE SET value=excluded.value',
                                (*location, data))
                altered.setdefault(partition, []).append(key)
    deleted = original.keys() - written
    if deleted:
        raise OSError('stockroom rows are retained rather than removed')
    if altered:
        listing = stable({key: sorted(values) for key, values in altered.items()})
        checksum = sha256((action + '\n' + listing).encode()).hexdigest()
        current.execute('INSERT INTO activity (action,changes,checksum) VALUES (?,?,?)', (action, listing, checksum))


@contextmanager
def deskfile(path, action=None):
    source = Path(path)
    source.parent.mkdir(exist_ok=True, parents=True)
    con = sqlite3.connect(source, isolation_level=None, timeout=3)
    try:
        con.executescript(DDL)
        con.execute('BEGIN IMMEDIATE' if action else 'BEGIN')
        state, before = load(con)
        yield state
        if action is not None:
            apply(con, action, state, before)
        con.commit()
    except BaseException:
        con.rollback()
        raise
    finally:
        con.close()
