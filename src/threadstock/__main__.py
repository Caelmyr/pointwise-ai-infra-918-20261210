from argparse import ArgumentParser
import json
from pathlib import Path
import sqlite3
import sys

from .desk import StockDesk
from .httpgate import serve
from .probes import bench, demo, fuzz
from .workfile import export_copy


def parse():
    parser = ArgumentParser(description='Bindery thread offcut stockroom')
    parser.add_argument('--file', type=Path, default=Path('var/thread.sqlite'))
    commands = parser.add_subparsers(dest='verb', required=True)
    apply = commands.add_parser('apply')
    apply.add_argument('operation')
    apply.add_argument('form', type=Path)
    read = commands.add_parser('view')
    read.add_argument('operation')
    read.add_argument('query', nargs='*')
    for label in ('bench', 'fuzz'):
        command = commands.add_parser(label)
        command.add_argument('--amount', type=int, default=125)
        command.add_argument('--loops', type=int, default=5 if label == 'bench' else 37)
        if label == 'bench':
            command.add_argument('--width', type=int, default=17)
        else:
            command.add_argument('--seed', type=int, default=1339)
    commands.add_parser('demo')
    server = commands.add_parser('serve')
    server.add_argument('--port', type=int, default=8080)
    server.add_argument('--host', default='127.0.0.1')
    backup = commands.add_parser('copy')
    backup.add_argument('destination', type=Path)
    return parser.parse_args()


def search(terms):
    named = {}
    for term in terms:
        key, separator, value = term.partition('=')
        if not separator or not key or key in named:
            raise ValueError('use each field=value only once')
        named[key] = value
    return named


def run(args):
    desk = StockDesk(args.file)
    match args.verb:
        case 'apply': return desk.submit(args.operation, json.loads(args.form.read_text(encoding='utf-8')))
        case 'view': return desk.show(args.operation, search(args.query))
        case 'demo': return demo()
        case 'copy': return export_copy(args.file, args.destination)
        case 'serve': return serve(desk, args.host, args.port)
    if not 1 <= args.amount <= 6000 or not 1 <= args.loops <= 1000:
        raise ValueError('probe size outside stockroom capacity')
    if args.verb == 'bench':
        if not 1 <= args.width <= 6000:
            raise ValueError('invalid bench chunk width')
        return bench(args.amount, args.width, args.loops)
    result = fuzz(args.amount, args.loops, args.seed)
    if result['same'] != args.loops:
        raise ValueError('stockroom observation accounting drifted')
    return result


def main():
    try:
        result = run(parse())
    except (TypeError, ValueError, OSError, sqlite3.Error, LookupError) as issue:
        print(json.dumps({'error': str(issue)}, ensure_ascii=False), file=sys.stderr)
        return 2
    if result is not None:
        print(json.dumps(result, sort_keys=True, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
