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
    # 一格可能有多筆紀錄（例如背景子任務）；任何一筆卡在提示框就算整格卡住。
    blocked = next((r for r in records if r.get('state') == 'blocked'), None)
    if blocked:
        record = dict(record, state='blocked', kind=blocked.get('kind', ''))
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
    if pane == os.environ.get('REX_BLOCK'):
        fail('未送出：目標是自己這一格')
    try:
        before = status(rex, pane)
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or '').strip()
        fail(f'未送出：查不到 pane {pane} 的狀態（pane 不存在或 rex 本身出錯）' + (f'：{detail}' if detail else ''))
    if before['state'] == 'unknown':
        fail(f'未送出：{pane} 沒有代理人回報狀態，可能只是 shell，輸入會被當指令執行；'
             f'請先用 rex capture -b {pane} 查看。')
    if before['state'] == 'blocked':
        fail(f"未送出：對方卡在 {before.get('kind', 'blocked')}，輸入可能回答提示框，"
             f'請先用 rex capture -b {pane} 查看。')
    subprocess.run([rex, 'send', '-b', pane, '--', message], stdin=subprocess.DEVNULL, check=True)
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
    if not args.pane.strip():
        fail('pane 不可為空：空值會讓 Rex 改用自己這一格或目前焦點')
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
