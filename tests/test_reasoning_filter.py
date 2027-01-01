import importlib.machinery
import importlib.util
import io
import json
import pathlib
import unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
loader = importlib.machinery.SourceFileLoader('jeebs_reasoning_test', str(ROOT / 'ask-jeebs.pyw'))
spec = importlib.util.spec_from_loader(loader.name, loader)
j = importlib.util.module_from_spec(spec)
loader.exec_module(j)


class Response:
    def __init__(self, payload, content_type='application/json'):
        self.buffer = io.BytesIO(payload)
        self.headers = {'Content-Type': content_type}

    def __enter__(self): return self
    def __exit__(self, *_): self.buffer.close()
    def read(self, *args): return self.buffer.read(*args)

    def __iter__(self):
        return iter(self.buffer.getvalue().splitlines(keepends=True))


class ReasoningFilterTests(unittest.TestCase):
    def test_complete_think_blocks_are_removed_but_answer_is_preserved(self):
        text = 'Before <think>private deliberation</think>After <think>more</think> end.'
        self.assertEqual(j.strip_reasoning(text), 'Before After  end.')

    def test_unmatched_closing_tag_discards_reasoning_preamble_but_keeps_answer(self):
        self.assertEqual(j.strip_reasoning('Private preamble.</think> The answer is 42.'), ' The answer is 42.')

    def test_unmatched_closing_tag_split_across_chunks_never_exposes_preamble(self):
        parser = j.ReasoningFilter()
        self.assertEqual(parser.feed('Private preamble.'), '')
        self.assertEqual(parser.feed('</thi'), '')
        self.assertEqual(parser.feed('nk>The answer is 42.'), 'The answer is 42.')
        self.assertEqual(parser.feed(final=True), '')

    def test_untagged_stream_is_released_intact_at_completion(self):
        parser = j.ReasoningFilter()
        self.assertEqual(parser.feed('A normal '), '')
        self.assertEqual(parser.feed('answer.'), '')
        self.assertEqual(parser.feed(final=True), 'A normal answer.')

    def test_open_and_close_tags_split_across_stream_chunks(self):
        parser = j.ReasoningFilter()
        visible = ''.join(parser.feed(chunk) for chunk in (
            'Visible <thi', 'nk>PRIVATE', '</thi', 'nk> answer'))
        visible += parser.feed(final=True)
        self.assertEqual(visible, 'Visible  answer')
        self.assertNotIn('PRIVATE', visible)
        self.assertNotIn('<think', visible.casefold())
        self.assertNotIn('</think', visible.casefold())

    def test_unmatched_open_tag_hides_rest_of_stream(self):
        parser = j.ReasoningFilter()
        visible = parser.feed('Answer <think>private') + parser.feed(final=True)
        self.assertEqual(visible, 'Answer ')

    def test_plain_answer_without_reasoning_tags_is_unchanged(self):
        text = 'A normal answer with <thinking> as ordinary text.'
        self.assertEqual(j.strip_reasoning(text), text)

    def test_nonstream_api_drops_separate_reasoning_fields_and_tags(self):
        payload = {'choices': [{'message': {
            'role': 'assistant', 'content': '<think>hidden</think>Visible.</think>',
            'reasoning_content': 'separate hidden text', 'reasoning': 'another hidden field',
            'analysis': 'also not answer text'}}]}
        events = []
        cfg = {'base_url': 'http://fixture/v1', 'recall_bang': True}
        with patch.object(j, 'request', return_value=Response(json.dumps(payload).encode())):
            result = j.completion(cfg, 'fixture', [], [], lambda *x: events.append(x), j.CancelJob())
        self.assertEqual(result['content'], 'Visible.')
        self.assertFalse({'reasoning_content', 'reasoning', 'analysis'} & set(result))

    def test_ordinary_nonstream_response_is_not_reasoning_filtered(self):
        payload = {'choices': [{'message': {
            'role': 'assistant', 'content': 'Visible <think>ordinary content</think> remains.',
            'reasoning_content': 'ordinary separate field'}}]}
        with patch.object(j, 'request', return_value=Response(json.dumps(payload).encode())):
            result = j.completion({'base_url': 'http://fixture/v1'}, 'fixture', [], [], lambda *_: None,
                                  j.CancelJob())
        self.assertEqual(result['content'], 'Visible <think>ordinary content</think> remains.')
        self.assertEqual(result['reasoning_content'], 'ordinary separate field')

    def test_streaming_api_never_previews_reasoning_fields_or_split_tags(self):
        chunks = [
            {'choices': [{'delta': {'content': 'Answer <thi', 'reasoning_content': 'PRIVATE FIELD'}}]},
            {'choices': [{'delta': {'content': 'nk>PRIVATE BLOCK</thi'}}]},
            {'choices': [{'delta': {'content': 'nk> remains.', 'reasoning': 'PRIVATE TOO'}}]},
            {'choices': [{'delta': {'content': '</think>'}}]},
        ]
        payload = ''.join('data: ' + json.dumps(chunk) + '\n\n' for chunk in chunks) + 'data: [DONE]\n\n'
        events = []
        cfg = {'base_url': 'http://fixture/v1', 'recall_bang': True}
        with patch.object(j, 'request', return_value=Response(payload.encode(), 'text/event-stream')):
            result = j.completion(cfg, 'fixture', [], [], lambda *x: events.append(x), j.CancelJob())
        previews = [value for key, value in events if key == 'preview']
        self.assertEqual(result['content'], 'Answer  remains.')
        self.assertTrue(previews)
        self.assertTrue(all('PRIVATE' not in text and '<think' not in text.casefold()
                            and '</think' not in text.casefold() for text in previews))

    def test_ordinary_history_and_export_are_not_reasoning_filtered(self):
        text = 'Result <think>ordinary content</think> remains.'
        history = j.visible_history([
            {'role': 'user', 'content': 'Question'},
            {'role': 'assistant', 'content': text},
        ])
        self.assertEqual(history[-1]['content'], text)
        with __import__('tempfile').TemporaryDirectory() as folder:
            path = j.write_chat_markdown([('Question', text)], pathlib.Path(folder))
            exported = path.read_text(encoding='utf-8-sig')
        self.assertIn(text, exported)

    def test_ordinary_stream_remains_progressive_and_unfiltered(self):
        chunks = [
            {'choices': [{'delta': {'content': 'Answer '}}]},
            {'choices': [{'delta': {'content': '<think>ordinary text</think>42.'}}]},
        ]
        payload = ''.join('data: ' + json.dumps(chunk) + '\n\n' for chunk in chunks) + 'data: [DONE]\n\n'
        events = []
        with patch.object(j, 'request', return_value=Response(payload.encode(), 'text/event-stream')):
            result = j.completion({'base_url': 'http://fixture/v1'}, 'fixture', [], [],
                                  lambda *x: events.append(x), j.CancelJob())
        previews = [value for key, value in events if key == 'preview']
        self.assertEqual(result['content'], 'Answer <think>ordinary text</think>42.')
        self.assertGreaterEqual(len(previews), 3)
        self.assertEqual(previews[0], 'Answer ')
        self.assertEqual(previews[1], result['content'])


if __name__ == '__main__':
    unittest.main()
