import importlib.machinery
import importlib.util
import pathlib
import tempfile
import unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
loader = importlib.machinery.SourceFileLoader('jeebs', str(ROOT / 'ask-jeebs.pyw'))
spec = importlib.util.spec_from_loader(loader.name, loader)
j = importlib.util.module_from_spec(spec)
loader.exec_module(j)


class PromptBangs(unittest.TestCase):
    def test_registry_reload_and_multiline(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(j, 'PROMPTS', pathlib.Path(folder) / 'prompts.json'):
            j.PROMPTS.write_text('{"edit":"FIRST"}', encoding='utf-8')
            self.assertEqual(j.parse_named_bang('!!edit line one\n\nline two'), 'FIRST\n\nline one\n\nline two')
            j.PROMPTS.write_text('{"edit":"SECOND", "custom-name":"CUSTOM"}', encoding='utf-8')
            self.assertEqual(j.parse_named_bang('!!edit\ntext'), 'SECOND\n\ntext')
            self.assertEqual(j.parse_named_bang('!!custom-name text'), 'CUSTOM\n\ntext')
            for query in ('!!missing text', '!!edit', '!!edit\n '):
                with self.assertRaises(ValueError):j.parse_named_bang(query)
            for content in ('{', '[]', '{"edit":3}', '{"edit":""}', '{"3":"prompt"}'):
                j.PROMPTS.write_text(content, encoding='utf-8')
                with self.assertRaises(ValueError):j.parse_named_bang('!!edit text')
            j.PROMPTS.write_bytes(b'\xff')
            with self.assertRaises(ValueError):j.parse_named_bang('!!edit text')
            j.PROMPTS.unlink()
            with self.assertRaises(ValueError):j.parse_named_bang('!!edit text')
            self.assertIsNone(j.parse_named_bang('ordinary query'))
            self.assertIsNone(j.parse_named_bang('!!3 question'))

    def test_numerical_bangs(self):
        cfg = dict(selected=['server:read'], tool_categories={'server:read':'Local'}, tool_bangs={'server:read':3})
        self.assertEqual(j.parse_bang(cfg, '!!3 question\nmore'), ('server:read', 'question\nmore'))
        self.assertEqual(j.parse_bang(cfg, 'ordinary query'), (None, 'ordinary query'))
        for query in ('!!4 question', '!!3'):
            with self.assertRaises(ValueError):j.parse_bang(cfg, query)

    def test_named_bang_followup_retains_original_request(self):
        previous=[{"role":"user","content":"headache"},{"role":"assistant","content":"rest"}]
        raw="!!eli5 solar power"
        events=[]
        cfg=dict(j.DEFAULT,scope="No tools",named_bang=True,original_request=raw)
        with patch.object(j,"model_id",return_value="fixture"), patch.object(j,"context_capacity",return_value=4096), patch.object(j,"completion",return_value={"content":"Solar panels convert sunlight."}) as complete:
            j.answer(cfg,previous+[{"role":"user","content":"PRIVATE TEMPLATE\n\nsolar power"}],lambda *a:events.append(a),j.CancelJob())
            self.assertEqual(complete.call_args.args[2][-1]["content"],"PRIVATE TEMPLATE\n\nsolar power")
            self.assertEqual(len(complete.call_args.args[2]),2)
            history=events[-1][1]
            self.assertEqual(history,previous+[{"role":"user","content":raw},{"role":"assistant","content":"Solar panels convert sunlight."}])
            j.answer(dict(j.DEFAULT,scope="No tools"),history+[{"role":"user","content":"Explain scientifically"}],lambda *a:None,j.CancelJob())
            self.assertEqual(complete.call_args.args[2][1:-1],history)

    def test_no_tools_pipeline_history_events_and_cancellation(self):
        history = [{'role':'user','content':'old question'}, {'role':'assistant','content':'old answer'},
                   {'role':'user','content':j.parse_named_bang('!!edit\nNew text')}]
        for named in (False, True):
            cfg = dict(j.DEFAULT, scope='No tools', named_bang=named)
            original = cfg.copy()
            events = []
            def complete(config, model, messages, tools, emit, stop):
                self.assertEqual(config, original)
                self.assertEqual(messages[1:], history[-1:] if named else history)
                self.assertEqual(tools, [])
                emit('preview', 'Revised')
                emit('timing', {'test': True})
                return {'content':'Revised'}
            with patch.object(j, 'model_id', return_value='test'), patch.object(j, 'context_capacity', return_value=4096), \
                 patch.object(j, 'completion', side_effect=complete), patch.object(j, 'discover', side_effect=AssertionError('MCP discovery')):
                self.assertEqual(j.answer(cfg, history, lambda *args:events.append(args), j.CancelJob()), 'Revised')
                self.assertEqual([event[0] for event in events], ['capacity','preview','timing','context'])
                self.assertEqual(events[-1][1], history + [{'role':'assistant','content':'Revised'}])
                stop = j.CancelJob()
                stop.set()
                with self.assertRaises(InterruptedError):j.answer(cfg, history, lambda *args:None, stop)
        with tempfile.TemporaryDirectory() as folder:
            path = j.write_chat_markdown([('!!edit\nNew text', 'Revised')], pathlib.Path(folder))
            self.assertIn('Revised', path.read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
