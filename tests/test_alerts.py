import asyncio
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import subprocess as sp
import tempfile
import time
import unittest
from unittest.mock import patch, Mock
from uuid import uuid4

from alerts import service, store, telegram, events, codex
from engines import ROOT, NOTIFY, command, settings, notifications
from scripts import notify


def uid():
    return str(uuid4())


class Alerts(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = patch.dict(os.environ, HOME=tmp.name)
        home.start()
        self.addCleanup(home.stop)
        self.root = Path(tmp.name) / 'projects'
        self.cfg = settings()
        self.options = self.cfg['notifications']
        self.options.update(enabled=True, buttons=True)
        self.db = store.connect()
        self.addCleanup(self.db.close)
        self.bot = Mock(owner=42, chat=42)
        self.bot.call.return_value = {'message_id': 10}
        check = patch.object(codex, 'inspect_thread', return_value='ready')
        self.check = check.start()
        self.addCleanup(check.stop)
        send = patch.object(codex, 'enqueue', return_value=True)
        self.queue = send.start()
        self.addCleanup(send.stop)

    def payload(self, kind='CONSENT', project='Atlas', **extra):
        meta = {'title': 'Configuration Android', 'phase': 3}
        if kind == 'CONSENT':
            meta['operation'] = 'Autoriser la modification de docs/setup.md pour Android ?'
        return {'type': 'agent-turn-complete', 'thread-id': uid(), 'turn-id': uid(),
                'input-messages': ['$orchestrator'], 'cwd': str(self.root / project),
                'last-assistant-message': f'privé\nPP {json.dumps(meta)}\n[{kind}]', **extra}

    def create(self, payload=None):
        data = payload or self.payload()
        notify.handle(data, self.cfg)
        return self.db.execute('SELECT * FROM events WHERE thread=?', (data['thread-id'],)).fetchone()

    def publish(self, row):
        service.send(self.db, self.bot, self.options, self.root, row)
        return store.get(self.db, row['id'])

    def callback(self, row):
        return {'id': 'q', 'from': {'id': 42, 'is_bot': False}, 'data': row['id'],
                'message': {'chat': {'id': 42, 'type': 'private'},
                            'message_id': row['message'], 'text': events.render(row['project'], row['kind'])}}

    def click(self, query):
        return service.route(self.db, self.bot, self.options, self.root, query)

    def submit(self, row, prompt, turn=None):
        payload = dict(hook_event_name='UserPromptSubmit', prompt=prompt, session_id=row['thread'],
                       turn_id=turn or uid(), cwd=str(self.root / row['project']))
        with redirect_stdout(StringIO()) as out:
            notify.handle(payload, self.cfg, 'submit')
        return out.getvalue()

    def test_events(self):
        for kind, label in [('REVIEW', 'Need Review 🟢'), ('DONE', 'Done ✅'),
                            ('BLOCKED', 'Blocked 🔴'), ('CONSENT', 'Need Approval 🟠')]:
            data = self.payload(kind)
            self.check.return_value = 'ready' if kind == 'CONSENT' else 'outgoing'
            row = self.publish(self.create(data))
            msg = self.bot.call.call_args.kwargs
            self.assertEqual(msg['text'], 'Atlas · ' + label)
            self.assertNotIn('privé', str(dict(row)))
            self.assertEqual('reply_markup' in msg, kind == 'CONSENT')
            if kind == 'CONSENT':
                button = msg['reply_markup']['inline_keyboard'][0][0]
                self.assertEqual(button, {'text': '✅ GO', 'callback_data': row['id']})
                self.assertLessEqual(len(row['id'].encode()), 64)
                self.assertNotIn(row['operation'], msg['text'])
            self.options[kind.lower()] = False
            self.assertIsNone(self.create(self.payload(kind)))

    def test_display_name_never_changes_routing(self):
        for project, name in [('PilotTest-6bXwp8sL', 'PilotTest'),
                              ('PilotTestB-tThUvz3u', 'PilotTestB'),
                              ('Affiliate-Factory', 'Affiliate-Factory'),
                              ('Atlas-12345678', 'Atlas-12345678')]:
            row = self.publish(self.create(self.payload(project=project)))
            self.assertEqual(self.bot.call.call_args.kwargs['text'], name + ' · Need Approval 🟠')
            self.click(self.callback(row))
            self.assertEqual(self.queue.call_args.args[0]['project'], project)
            self.assertEqual(self.queue.call_args.args[0]['thread'], row['thread'])

    def test_details_is_not_consent(self):
        row = self.publish(self.create())
        buttons = self.bot.call.call_args.kwargs['reply_markup']['inline_keyboard'][0]
        query = self.callback(row)
        query['data'] = buttons[1]['callback_data']
        self.assertLessEqual(len(query['data'].encode()), 64)
        self.click(query)
        full = self.bot.call.call_args.kwargs['text']
        self.assertEqual(full, 'Atlas · Need Approval 🟠\n\n' + row['operation'])
        query['message']['text'] = full
        self.click(query)
        self.assertEqual(self.bot.call.call_args.kwargs['text'], 'Atlas · Need Approval 🟠')
        self.queue.assert_not_called()
        self.assertEqual(store.get(self.db, row['id'])['state'], 'pending')
        self.click(dict(query, data=row['id']))
        self.queue.assert_called_once()

    def test_long_form_button_still_valid(self):
        row = self.publish(self.create())
        q = self.callback(row)
        q['message']['text'] = row['body']
        self.click(q)
        self.queue.assert_called_once()

    def test_readable_closing(self):
        for heading, kind in events.HEADINGS.items():
            text = f"**{heading}** — Autorises-tu le changement de couleur du modèle 3 ?"
            row = self.create(self.payload(**{'last-assistant-message': 'Privé\n' + text}))
            self.assertEqual(row['kind'], kind)
            self.assertNotIn('Privé', row['body'])
            self.assertEqual(bool(row['operation']), kind == 'CONSENT')
            self.assertIsNone(events.parse(text + '\n' + text))
            self.assertIsNone(events.parse(text + '\nsuite'))
        self.assertIsNone(events.parse('**Bilan prêt** — Voilà.\nPP {}\n[REVIEW]'))

    def test_unsafe_scope_shows_only_status_without_buttons(self):
        for question in ('Autorises-tu la fusion de dev ' + 'c' * 40 + ' vers main ?',
                         'Autorises-tu ce token sensible ?', 'Réponds dans Codex.',
                         'Autorises-tu ' + 'une opération ' * 25 + '?'):
            text = '**Accord demandé** — ' + question
            self.assertEqual(events.parse(text), ('CONSENT', {}))
            row = self.publish(self.create(self.payload(**{'last-assistant-message': text})))
            self.assertNotIn(question, str(dict(row)))
            self.assertNotIn('reply_markup', self.bot.call.call_args.kwargs)
            self.assertEqual(self.bot.call.call_args.kwargs['text'], 'Atlas · Need Approval 🟠')
        self.assertEqual(events.parse('PP ' + json.dumps({'operation': 'x' * 40})
                                      + '\n[CONSENT]'), ('CONSENT', {}))

    def test_resumed_turn_requires_skill_evidence(self):
        data = self.payload(**{'input-messages': ['continue'],
                               'last-assistant-message': '**Bilan prêt** — À relire.'})
        self.assertIsNone(self.create(data))
        self.check.return_value = 'orchestrator'
        self.assertEqual(self.create(data)['kind'], 'REVIEW')
        self.assertIsNone(self.create(dict(data, agent_id='worker', **{'thread-id': uid()})))

    def test_autonomous_resume_and_single_final(self):
        data = self.payload('DONE', **{'input-messages': ['continue'],
                                      'last-assistant-message': '**Projet terminé** — Terminé.'})
        thread = data['thread-id']
        goal = dict(threadId=thread, objective='$autonomous-roadmap privé', createdAt=100)
        for status in ('active', 'paused', 'blocked', 'budgetLimited', 'usageLimited', 'complete'):
            self.check.return_value = codex.goal_origin(dict(goal, status=status), thread, False)
            for kind in ('REVIEW', 'BLOCKED', 'CONSENT'):
                self.assertIsNone(self.create(self.payload(kind, **{'thread-id': thread})))
            if status != 'complete':
                self.assertIsNone(self.create(data))
        row = self.create(data)
        self.assertNotIn('privé', str(dict(row)))
        self.check.return_value = 'outgoing'
        self.publish(row)
        self.db.close()
        self.db = store.connect()
        self.addCleanup(self.db.close)
        store.recover(self.db)
        self.check.return_value = codex.goal_origin(dict(goal, status='complete'), thread, False)
        self.create(dict(data, **{'turn-id': uid()}))
        self.assertEqual(self.db.execute('SELECT count(*) FROM events').fetchone()[0], 1)
        self.bot.call.assert_called_once()
        self.assertEqual(self.bot.call.call_args.kwargs['text'], 'Atlas · Done ✅')
        self.assertNotIn('reply_markup', self.bot.call.call_args.kwargs)
        self.check.return_value = codex.goal_origin(
            dict(goal, status='complete', createdAt=101), thread, False)
        self.create(dict(data, **{'turn-id': uid()}))
        self.assertEqual(self.db.execute('SELECT count(*) FROM events').fetchone()[0], 2)

    def test_pilot_installation_accepts_only_verified_goal_completion(self):
        installation = Path.home() / 'tools' / 'project-pilot'
        with patch.object(events, 'ROOT', installation), patch.object(notify, 'ROOT', installation):
            data = self.payload('DONE', cwd=str(installation))
            self.check.return_value = 'orchestrator'
            self.assertIsNone(self.create(data))
            self.check.return_value = codex.Goal('complete', 'pilot:abc')
            for kind in ('CONSENT', 'REVIEW', 'BLOCKED'):
                self.assertIsNone(self.create(self.payload(kind, cwd=str(installation))))
            self.assertIsNone(self.create(dict(data, cwd=str(installation.parent / 'other'))))
            self.assertIsNone(self.create(dict(data, agent_id='worker')))
            self.assertEqual(self.create(data)['id'], 'pilot:abc')

    def test_goal_requires_authenticated_objective(self):
        self.check.return_value = 'orchestrator'
        for text in ('$autonomous-roadmap projet', '/goal $autonomous-roadmap suite',
                     '[$autonomous-roadmap](/tmp/skills/autonomous-roadmap/SKILL.md)'):
            self.assertTrue(events.GOAL.match(text))
            data = self.payload('DONE', **{'input-messages': [text]})
            self.assertIsNone(self.create(data))
        for text in ('/goal autre', '$autonomous-roadmap-other', 'mention $autonomous-roadmap'):
            self.assertFalse(events.GOAL.match(text))

    def test_title_punctuation(self):
        for title in ['Phase 6 — Nouvelles niches', 'Phase 6 : SEO', 'Android – MVP']:
            payload = self.payload('REVIEW', **{'last-assistant-message':
                                               'PP ' + json.dumps(dict(title=title)) + '\n[REVIEW]'})
            self.publish(self.create(payload))
            self.assertEqual(self.bot.call.call_args.kwargs['text'], 'Atlas · Need Review 🟢')
        for bad in ['https://example.org', 'token: abc', '1234567:abc']:
            self.assertIsNone(events.parse('PP ' + json.dumps(dict(title=bad)) + '\n[REVIEW]'))

    def test_no_scope_no_button(self):
        self.check.return_value = 'outgoing'
        row = self.publish(self.create(self.payload(project='Trading-Lab', **{
            'last-assistant-message': 'PP {}\n[CONSENT]'})))
        self.assertEqual(self.bot.call.call_args.kwargs['text'], 'Trading-Lab · Need Approval 🟠')
        self.assertEqual(row['state'], 'sent')
        self.assertNotIn('reply_markup', self.bot.call.call_args.kwargs)

    def test_filters(self):
        for change in [{'agent_id': 'worker'}, {'agent-id': 'worker'}, {'type': 'progress'},
                       {'input-messages': ['hello']}, {'cwd': '/outside'},
                       {'cwd': str(self.root / '.worktrees/Atlas/1.A')}]:
            self.assertIsNone(self.create(self.payload(**change)))
        for text in ['bonjour', '[DONE]', 'PP {}\n[REVIEW]\nsuite', 'PP {}\n[OTHER]',
                     'PP {"title":"token privé"}\n[DONE]', 'PP {"title":"x@y.fr"}\n[DONE]',
                     'PP {"log":"test"}\n[DONE]', 'PP {"title":"a\\nb"}\n[DONE]']:
            self.assertIsNone(self.create(self.payload(**{'last-assistant-message': text})))
        self.check.return_value = 'foreign'
        self.publish(self.create())
        self.bot.call.assert_not_called()

    def test_global_hook_modes_and_claude(self):
        for mode in ('new','open','start'):
            args = command(self.cfg, 'codex', 'Atlas', self.root, mode)
            self.assertFalse(any(arg.startswith('notify=') for arg in args))
            args = command(self.cfg, 'claude', 'Atlas', self.root, mode)
            self.assertIn('--settings', args)
        for hook in ('SubagentStop','Stop'):
            data = dict(hook_event_name=hook, session_id='session', cwd=str(self.root/'Atlas'),
                        last_assistant_message='PP {"operation":"Confirmer le test"}\n[CONSENT]')
            notify.handle(data, self.cfg, 'claude', 'Atlas')
            if hook == 'SubagentStop':
                self.assertIsNone(self.db.execute('SELECT * FROM events').fetchone())
        row = self.publish(self.db.execute('SELECT * FROM events').fetchone())
        self.assertEqual(row['state'], 'sent')
        self.assertNotIn('reply_markup', self.bot.call.call_args.kwargs)

    @patch('engines.daemon_available', return_value=True)
    def test_shared_launch(self, daemon):
        for mode in ('new','open','start'):
            args = command(self.cfg, 'codex', 'Atlas', self.root/'.worktrees/Atlas', mode)
            self.assertIn('unix://', args)
            self.assertIn('agents.max_concurrent_threads_per_session=20', args)
            self.assertIn('agents.max_depth=1', args)
            self.assertEqual(args[args.index('--cd')+1], str(self.root / 'Atlas'))
            self.assertNotIn('--add-dir', args)
            self.assertIn('workspace-write', args)
            self.assertNotIn('--yolo', args)
        daemon.return_value = False
        args = command(self.cfg, 'codex', 'Atlas', self.root/'.worktrees/Atlas', 'start')
        self.assertIn('--add-dir', args)
        self.assertNotIn('--remote', args)

    def test_duplicate_and_parallel(self):
        first = self.payload()
        self.create(first)
        a = self.publish(self.create(first))
        b = self.publish(self.create(self.payload(project='Bravo', **{'input-messages':['$project-init']})))
        self.assertEqual(self.db.execute('SELECT count(*) FROM events').fetchone()[0], 2)
        self.click(self.callback(b))
        self.assertEqual(self.queue.call_args.args[0]['thread'], b['thread'])
        self.assertEqual(store.get(self.db, a['id'])['state'], 'pending')
        self.click(self.callback(a))
        self.assertEqual(self.queue.call_args.args[0]['thread'], a['thread'])

    def test_refusals(self):
        row = self.publish(self.create())
        for field, value in [('from', {'id': 43, 'is_bot': False}), ('from', {'id':42,'is_bot':True}),
                             ('chat', {'id': 43, 'type':'private'}), ('chat', {'id':42,'type':'group'}),
                             ('message_id', 45), ('text','autre'), ('data','id inconnu')]:
            q = self.callback(row)
            target = q if field in ('from','data') else q['message']
            target[field] = value
            self.click(q)
        self.queue.assert_not_called()
        self.assertEqual(store.get(self.db, row['id'])['state'], 'pending')

    def test_replay_and_confirmation(self):
        row = self.publish(self.create())
        query = self.callback(row)
        for key in ('q','q','other'):
            self.click(dict(query, id=key))
        self.queue.assert_called_once()
        self.assertEqual(store.get(self.db, row['id'])['state'], 'queued')
        service.refresh(self.db, self.bot)
        self.assertEqual(self.bot.call.call_args.kwargs['text'], 'Working ⚙️')
        turn = uid()
        message = codex.ticket(row['id'])
        response = json.loads(self.submit(row, message, turn))['hookSpecificOutput']['additionalContext']
        for field in ('id', 'turn', 'operation', 'project'):
            self.assertIn(row[field], response)
        self.assertEqual(self.submit(row, message), '')
        self.assertEqual(store.get(self.db, row['id'])['state'], 'accepted')
        notify.handle(self.payload(**{'thread-id':row['thread'], 'turn-id':turn,
                                      'last-assistant-message':'Confirmation'}), self.cfg)
        self.assertEqual(store.get(self.db, row['id'])['state'], 'received')
        service.refresh(self.db, self.bot)
        self.assertEqual(self.bot.call.call_args.kwargs['text'], 'Working ⚙️')
        self.assertEqual(self.bot.call.call_args.kwargs['reply_markup'], {'inline_keyboard': []})

    def test_manual_answer_and_race(self):
        for when in ('before','during'):
            row = self.publish(self.create())
            if when == 'during':
                self.click(self.callback(row))
            self.submit(row, 'Changer le périmètre')
            self.click(self.callback(row))
            self.assertEqual(self.submit(row, codex.ticket(row['id'])), '')
            self.assertEqual(store.get(self.db, row['id'])['state'], 'stale')
        self.queue.assert_called_once()

    def test_expiry_retention(self):
        row = self.publish(self.create())
        with patch.object(time, 'time', return_value=row['expires'] + 1):
            self.click(self.callback(row))
            self.assertEqual(store.get(self.db, row['id'])['state'], 'expired')
        self.queue.assert_not_called()
        with patch.object(time, 'time', return_value=row['created'] + 8*86400):
            store.maintain(self.db, self.options)
        self.assertIsNone(store.get(self.db, row['id']))

    def test_unavailable_codex(self):
        for state in ('unknown','unavailable','stale','foreign'):
            self.check.return_value = 'ready'
            row = self.publish(self.create())
            self.check.return_value = state
            self.click(self.callback(row))
        self.queue.assert_not_called()
        self.check.return_value = 'ready'
        row = self.publish(self.create())
        self.queue.return_value = False
        self.click(self.callback(row))
        self.assertEqual(store.get(self.db, row['id'])['state'], 'unknown')
        self.assertEqual(self.submit(row, codex.ticket(row['id'])), '')

    def test_telegram_failure(self):
        row = self.create()
        self.bot.call.side_effect = telegram.Retry(10)
        with self.assertRaises(telegram.Retry):
            self.publish(row)
        self.assertEqual(store.get(self.db, row['id'])['state'], 'new')
        self.bot.call.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            self.publish(row)
        self.assertEqual(store.get(self.db, row['id'])['state'], 'unknown')
        self.publish(row)
        self.assertEqual(self.bot.call.call_count, 2)

    def test_crash_recovery_and_offset(self):
        row = self.publish(self.create())
        store.change(self.db, row['id'], 'pending', 'routing')
        self.db.close()
        self.db = store.connect()
        self.addCleanup(self.db.close)
        store.recover(self.db)
        self.assertEqual(store.get(self.db, row['id'])['state'], 'unknown')
        self.bot.call.return_value = [{'update_id':123,'callback_query':self.callback(row)}]
        service.cycle(self.db, self.bot, self.options, self.root)
        self.assertEqual(self.db.execute('SELECT offset FROM polling').fetchone()[0], 124)
        self.queue.assert_not_called()

    def test_absent_and_disabled(self):
        self.assertFalse(notifications({}))
        self.assertFalse(notifications(settings()))
        self.options['enabled'] = False
        self.assertIsNone(self.create())
        with self.assertRaises(FileNotFoundError):
            telegram.private(telegram.location())
        bad = sp.run([NOTIFY, '{invalid'], capture_output=True)
        self.assertEqual((bad.returncode,bad.stderr,bad.stdout), (0,b'',b''))

    def test_no_secrets(self):
        path = telegram.location()
        path.parent.mkdir(parents=True)
        path.write_text('{}')
        path.chmod(0o644)
        with self.assertRaises(PermissionError):
            telegram.private(path)
        path.chmod(0o600)
        self.assertEqual(telegram.private(path), {})
        result = sp.run(['git','grep','-IlE',r'[0-9]{7,}:[a-zA-Z0-9_-]{30,}', '--'],cwd=ROOT)
        self.assertEqual(result.returncode, 1)
        sp.run(['git','check-ignore','-q','telegram.json'],cwd=ROOT,check=True)


class Routing(unittest.TestCase):
    def setUp(self):
        self.row = dict(thread=uid(), project='Demo', turn=uid(), id='opaque', kind='CONSENT',
                        body='🟠 Demo\n\nConfirmer le test', operation='Confirmer le test')
        self.thread = dict(id=self.row['thread'], cwd='/projects/Demo', parentThreadId=None,
                           agentRole=None, source='cli', ephemeral=False, status={'type':'idle'},
                           canAcceptDirectInput=True)
        self.last = dict(id=self.row['turn'], status='completed',
                         items=[dict(type='agentMessage', phase='final_answer',
                                     text='PP {"operation":"Confirmer le test"}\n[CONSENT]')])
        self.hook = dict(eventName='userPromptSubmit', enabled=True, trustStatus='trusted',
                         command=str(NOTIFY)+' submit', **{'async':False})
        self.replies = {'initialize': {}, 'thread/read': {'thread': self.thread},
                        'thread/queue/list': dict(data=[], nextCursor=None),
                        'thread/turns/list': dict(data=[self.last]),
                        'hooks/list': dict(data=[dict(hooks=[self.hook])])}

    async def send(self, message):
        self.request = json.loads(message)

    async def recv(self):
        return json.dumps(dict(id=self.request['id'], result=self.replies[self.request['method']]))

    def inspect(self, turn=None):
        return asyncio.run(codex.inspect(self, self.row, Path('/projects'), turn))

    def test_skill_from_first_user_messages(self):
        def read():
            return asyncio.run(codex.inspect(self, self.row, Path('/projects'), check_skill=True))
        self.assertEqual(read(), 'foreign')
        item = dict(type='userMessage', content=[dict(type='text', text='$orchestrator reprise')])
        self.last['items'].append(item)
        self.assertEqual(read(), 'orchestrator')
        with patch.dict(self.thread, parentThreadId=uid()):
            self.assertEqual(read(), 'foreign')
        with patch.dict(item, type='agentMessage'):
            self.assertEqual(read(), 'foreign')

    def test_literal_goal_when_tui_does_not_create_native_goal(self):
        self.replies['thread/goal/get'] = dict(goal=None)
        self.row.update(kind='DONE', operation=None)
        text = '/goal $autonomous-roadmap Termine la roadmap'
        item = dict(type='userMessage', content=[dict(type='text', text=text)])
        self.last['items'].append(item)
        self.replies['thread/turns/list']['data'].append(
            dict(id=uid(), items=[dict(type='userMessage', content=[dict(type='text', text='$orchestrator')])]))
        origin = asyncio.run(codex.inspect(self, self.row, Path('/projects'), check_skill=True))
        self.assertEqual(origin.status, 'command')
        self.row.update(id=origin.key)
        self.assertEqual(self.inspect(), 'outgoing')
        with patch.dict(self.last, id=uid()):
            self.assertEqual(self.inspect(), 'stale')
        with patch.dict(item, type='agentMessage'):
            self.assertEqual(self.inspect(), 'stale')
        with patch.dict(self.row, kind='CONSENT'):
            self.assertEqual(self.inspect(), 'stale')
        with patch.dict(self.thread, parentThreadId=uid()):
            self.assertEqual(self.inspect(), 'foreign')

    def test_goal_daemon_verification_before_delivery(self):
        goal = dict(threadId=self.row['thread'], objective='$autonomous-roadmap privé',
                    status='complete', createdAt=100)
        self.replies['thread/goal/get'] = dict(goal=goal)
        self.row.update(kind='DONE', operation=None)
        root = Path('/projects')

        def origin():
            return asyncio.run(codex.inspect(self, self.row, root, check_skill=True))
        result = origin()
        self.assertIsInstance(result, codex.Goal)
        self.row.update(id=result.key)
        self.assertEqual(self.inspect(), 'outgoing')
        for change in (dict(status='active'), dict(createdAt=101),
                       dict(threadId=uid()), dict(objective='autre')):
            with patch.dict(goal, change):
                self.assertEqual(self.inspect(), 'stale')
        with patch.dict(self.thread, parentThreadId=uid()):
            self.assertEqual(self.inspect(), 'foreign')
        self.row.update(id='pilot:', project=ROOT.name)
        self.assertEqual(origin(), 'foreign')
        self.thread['cwd'] = str(ROOT)
        goal.update(objective='Objectif propre au dépôt installé')
        self.row.update(id=origin().key)
        self.assertEqual(self.inspect(), 'outgoing')
        self.row.update(kind='CONSENT')
        self.assertEqual(self.inspect(), 'foreign')

    def test_readable_consent_requires_exact_question(self):
        scope = 'Autorises-tu le test local du modèle 2 ?'
        self.last['items'][0]['text'] = '**Accord demandé** — ' + scope
        self.row.update(operation=scope, body='🟠 Demo\n\n' + scope)
        self.assertEqual(self.inspect(), 'ready')
        self.last['items'][0]['text'] = '**Accord demandé** — Réponds dans Codex.'
        self.assertEqual(self.inspect(), 'stale')

    def test_idle_active_and_unloaded(self):
        self.assertEqual(self.inspect(), 'ready')
        for status in ('active','notLoaded','systemError'):
            self.thread['status']['type'] = status
            self.assertEqual(self.inspect(), 'unavailable')

    def test_invalid_thread_or_hook(self):
        for key in ('id','cwd','agentRole','parentThreadId','source'):
            with patch.dict(self.thread, {key:'other'}):
                self.assertEqual(self.inspect(), 'foreign')
        self.hook['trustStatus'] = 'untrusted'
        self.assertEqual(self.inspect(), 'unavailable')

    def test_new_instruction_or_scope(self):
        with patch.dict(self.row, operation='Autre'):
            self.assertEqual(self.inspect(), 'stale')
        with patch.dict(self.last, id=uid()):
            self.assertEqual(self.inspect(), 'stale')
        with patch.dict(self.last['items'][0], text='PP {"operation":"Autre"}\n[CONSENT]'):
            self.assertEqual(self.inspect(), 'stale')
        self.replies['thread/queue/list']['data'] = [{'id':'manual'}]
        self.assertEqual(self.inspect(), 'stale')

    def test_arrival_race(self):
        self.thread['status']['type'] = 'active'
        turn = uid()
        self.replies['thread/turns/list']['data'].insert(0,dict(id=turn,status='inProgress'))
        self.assertEqual(self.inspect(turn), 'ready')
        self.last['id'] = uid()
        self.assertEqual(self.inspect(turn), 'stale')

    @patch('alerts.codex.sp.run')
    def test_queue_proof_and_argv(self, run):
        run.return_value = Mock(returncode=0, stdout='')
        self.assertFalse(codex.enqueue(self.row))
        args = run.call_args.args[0]
        self.assertEqual(args, ['codex','queue','--remote','unix://','--thread',self.row['thread'],
                                '--message',codex.ticket('opaque')])
        self.assertNotIn('GO', args[-1])
        run.return_value.stdout = f"Queued message {uid()} for thread {uid()}."
        self.assertFalse(codex.enqueue(self.row))
        run.return_value.stdout = f"Queued message {uid()} for thread {self.row['thread']}."
        self.assertTrue(codex.enqueue(self.row))
        run.side_effect = FileNotFoundError
        self.assertFalse(codex.enqueue(self.row))


class Transport(unittest.TestCase):
    def test_strict_metadata(self):
        for body in ['PP {', 'PP {"title":"A","title":"B"}', '[DONE]\nPP {}']:
            self.assertIsNone(events.parse(body + '\n[REVIEW]'))
        self.assertFalse(events.uuid('invalid'))

    @patch('alerts.telegram.http.client.HTTPSConnection')
    def test_connection_and_rate_limit(self, connect):
        bot = telegram.Bot('1:' + uid(), 42, 42)
        conn = connect.return_value
        conn.connect.side_effect = OSError
        with self.assertRaises(telegram.Retry):
            bot.call('getUpdates', timeout=6)
        conn.request.assert_not_called()
        conn.connect.side_effect = None
        conn.getresponse.return_value.read.return_value = json.dumps(
            dict(ok=False, error_code=429, parameters=dict(retry_after=41)))
        with self.assertRaises(telegram.Retry) as err:
            bot.call('getUpdates', timeout=6)
        self.assertEqual(err.exception.args, (41,))
        self.assertEqual(connect.call_args.args[0], 'api.telegram.org')
        conn.getresponse.return_value.read.return_value = '{"ok":true,"result":[]}'
        self.assertEqual(bot.call('getUpdates', timeout=6), [])

    def test_pairing_challenge(self):
        with tempfile.TemporaryDirectory() as home, patch.dict(os.environ, HOME=home), \
                patch('alerts.telegram.getpass', return_value='1:' + uid()), \
                patch('alerts.telegram.os.isatty', return_value=True), \
                patch('alerts.telegram.secrets.token_hex', return_value='challenge'), \
                patch('builtins.input', return_value='OUI'), redirect_stdout(StringIO()), \
                patch.object(telegram.Bot, 'call') as call:
            def message(i, text, kind):
                return {'update_id': i, 'message': {'text': text, 'chat': {'id':i,'type':kind},
                                                     'from': {'id':i,'is_bot':False}}}
            call.side_effect = [{'username':'test'}, [message(1,'other','private'),
                                message(2,'challenge','group'), message(3,'challenge','private')]]
            telegram.pair()
            path = telegram.location()
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(telegram.private(path)['chat_id'], 3)
            with self.assertRaises(FileExistsError):
                telegram.pair()
