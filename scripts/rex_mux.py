#!/usr/bin/env python3
"""Inspect Rex agent turns, wait for a state, or send a checked message."""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time


def fail(message):
    print(message, file=sys.stderr)
    raise SystemExit(2)


def binary():
    if 'REX_BIN' in os.environ:
        return os.environ['REX_BIN']
    path = shutil.which('rex')
    if not path and os.environ.get('REX_BIN_DIR'):
        path = shutil.which(os.path.join(os.environ['REX_BIN_DIR'], 'rex'))
    if not path:
        fail('找不到 rex，請設定 REX_BIN 或 REX_BIN_DIR')
    return path


def status(rex, pane):
    result = subprocess.run([rex, 'block', 'call', '-b', pane, 'program_status'],
                            capture_output=True, text=True, check=True)
    records = json.loads(result.stdout)['records']
    if not records:
        return {'state': 'unknown'}
    record = records[0]
    if record.get('state') not in ('idle', 'working', 'done', 'blocked', 'error'):
        record['state'] = 'idle'
    return record


def wait(rex, pane, until, timeout):
    deadline = time.monotonic() + timeout
    previous = None
    while True:
        record = status(rex, pane)
        state = record['state']
        if state != previous:
            line = ' '.join(f"{key}={record.get(key, '')}" for key in
                            ('state', 'kind', 'msg', 'updated_at'))
            print(' '.join(line.splitlines()), flush=True)
            previous = state
        if state in until:
            return 0
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return 124
        time.sleep(min(1, remaining))


def send(rex, pane, message):
    try:
        before = status(rex, pane)
    except subprocess.CalledProcessError:
        fail(f'未送出：找不到 pane {pane}')
    if before['state'] == 'unknown':
        fail(f'未送出：{pane} 沒有代理人回報狀態，可能只是 shell，輸入會被當指令執行；'
             f'請先用 rex capture -b {pane} 查看。')
    if before['state'] == 'blocked':
        fail(f"未送出：對方卡在 {before.get('kind', 'blocked')}，輸入可能回答提示框，"
             f'請先用 rex capture -b {pane} 查看。')
    subprocess.run([rex, 'send', '-b', pane, message], check=True)
    subprocess.run([rex, 'send-key', '-b', pane, 'enter'], check=True)
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        updated = status(rex, pane).get('updated_at')
        if updated and updated != before.get('updated_at'):
            print(f'sent → {pane}', file=sys.stderr)
            return 0
        time.sleep(0.5)
    fail(f'送達未確認：{pane}')


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('status').add_argument('pane')
    watcher = commands.add_parser('wait')
    watcher.add_argument('pane')
    watcher.add_argument('--until', default='idle,done,blocked,error')
    watcher.add_argument('--timeout', type=float, default=600)
    sender = commands.add_parser('send')
    sender.add_argument('pane')
    sender.add_argument('message')
    args = parser.parse_args()
    rex = binary()
    try:
        if args.command == 'wait':
            return wait(rex, args.pane, args.until.split(','), args.timeout)
        if args.command == 'send':
            return send(rex, args.pane, args.message)
        print(json.dumps(status(rex, args.pane), ensure_ascii=False))
    except (OSError, subprocess.CalledProcessError, ValueError, KeyError) as exc:
        fail(f'rex: {exc}')


if __name__ == '__main__':
    sys.exit(main())
