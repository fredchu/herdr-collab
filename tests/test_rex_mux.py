import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
PANE = 'block:123'
STUB = '''#!/usr/bin/env python3
import json, sys
from pathlib import Path
state = Path('state.json')
args = sys.argv[1:]
if args == ['block', 'call', '-b', 'block:123', 'program_status']:
    print(state.read_text())
elif args[0] in ('send', 'send-key'):
    with open('calls', 'a') as log:
        print(json.dumps(args), file=log)
    if args[0] == 'send-key' and not Path('freeze').exists():
        state.write_text(json.dumps({'records': [{'state': 'done', 'updated_at': 'new'}]}))
else:
    sys.exit(1)
'''


@pytest.fixture
def rex(tmp_path, monkeypatch):
    stub = tmp_path / 'rex'
    stub.write_text(STUB)
    stub.chmod(0o755)
    monkeypatch.setenv('REX_BIN', str(stub))
    monkeypatch.chdir(tmp_path)

    def run(command, *args, state='done'):
        records = [] if not state else [{'state': state, 'kind': 'question', 'updated_at': 'old'}]
        Path('state.json').write_text(json.dumps({'records': records}))
        cmd = ([str(SCRIPTS / 'say.sh')] if command == 'say' else
               [sys.executable, str(SCRIPTS / 'rex_mux.py'), command])
        return subprocess.run([*cmd, PANE, *args], capture_output=True, text=True, timeout=15)
    return run


def test_empty_status(rex):
    result = rex('status', state=None)
    assert result.returncode == 0
    assert json.loads(result.stdout) == {'state': 'unknown'}


def test_already_done(rex):
    result = rex('wait', '--timeout', '0')
    assert result.returncode == 0
    assert result.stdout == 'state=done kind=question msg= updated_at=old\n'


def test_wait_timeout(rex):
    assert rex('wait', '--timeout', '0.1', state='working').returncode == 124


def test_blocked(rex):
    result = rex('send', 'hello', state='blocked')
    assert result.returncode == 2
    assert 'question' in result.stderr and f'rex capture -b {PANE}' in result.stderr
    assert not Path('calls').exists()


def test_no_agent_refused(rex):
    result = rex('send', '$(touch pwned)', state=None)
    assert result.returncode == 2
    assert '沒有代理人' in result.stderr
    assert not Path('calls').exists()


@pytest.mark.parametrize('command', ['send', 'say'])
def test_delivery(rex, monkeypatch, command):
    monkeypatch.setenv('HERDR_ENV', '1')
    monkeypatch.setenv('HERDR_COLLAB_MUX', 'rex')
    message = '第一行\nsecond line'
    result = rex(command, message)
    assert result.returncode == 0, result.stderr
    assert f'sent → {PANE}' in result.stderr
    assert [json.loads(line) for line in Path('calls').read_text().splitlines()] == [
        ['send', '-b', PANE, '--', message], ['send-key', '-b', PANE, 'enter']]


@pytest.mark.parametrize('message', ['- 結論：OK', '---', '-h', '-b=other'])
def test_dash_messages_sent_verbatim(rex, monkeypatch, message):
    monkeypatch.setenv('HERDR_COLLAB_MUX', 'rex')
    result = rex('say', message)
    assert result.returncode == 0, result.stderr
    assert json.loads(Path('calls').read_text().splitlines()[0]) == ['send', '-b', PANE, '--', message]


def test_empty_pane_refused(rex):
    result = subprocess.run([sys.executable, str(SCRIPTS / 'rex_mux.py'), 'send', '', 'hi'],
                            capture_output=True, text=True, timeout=15)
    assert result.returncode == 2 and 'pane 不可為空' in result.stderr
    assert not Path('calls').exists()


def test_self_pane_refused(rex, monkeypatch):
    monkeypatch.setenv('REX_BLOCK', PANE)
    result = rex('send', 'hi')
    assert result.returncode == 2 and '自己這一格' in result.stderr


def test_any_blocked_record_refuses(rex):
    records = [{'state': 'working', 'updated_at': 'old'}, {'id': 'job', 'state': 'blocked', 'kind': 'permission'}]
    Path('state.json').write_text(json.dumps({'records': records}))
    result = subprocess.run([sys.executable, str(SCRIPTS / 'rex_mux.py'), 'send', PANE, 'hi'],
                            capture_output=True, text=True, timeout=15)
    assert result.returncode == 2 and 'permission' in result.stderr
    assert not Path('calls').exists()


def test_status_failure_message(rex):
    result = subprocess.run([sys.executable, str(SCRIPTS / 'rex_mux.py'), 'send', 'block:other', 'hi'],
                            capture_output=True, text=True, timeout=15)
    assert result.returncode == 2 and '查不到 pane block:other 的狀態' in result.stderr


def test_unconfirmed(rex):
    Path('freeze').touch()
    result = rex('send', 'hello')
    assert result.returncode == 2
    assert '送達未確認' in result.stderr
