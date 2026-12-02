import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('case_decisions', ROOT / 'scripts/case_decisions.py')
TOOL = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(TOOL)


class DecisionCardsTest(unittest.TestCase):
    def test_real_evidence_retains_negative_result_and_boundary(self):
        result = TOOL.search([ROOT / 'skills/key-operator-opt/references/operators/mla_attention/case-index.md'],
                             'Split-K', {'platform': 'PPU', 'revision': 'unseen-version'})
        self.assertTrue(result['cards'])
        card = next(c for c in result['cards'] if '20260914' in c['title'])
        self.assertIn('0.901x', card['text'])
        self.assertIn('不能计入', card['text'])
        self.assertEqual(card['applicability'], 'requires_review')
        self.assertEqual(card['context_checks']['revision']['status'], 'unconfirmed')

    def test_fenced_heading_does_not_split_case_and_ranges_are_exact(self):
        body = '# Index\n## Case A\n- 环境：PPU\n```text\n## not a case\n```\n### 限制\n未验证 E2E\n## Case B\n- 状态：reverted\n'
        cards = TOOL.project(body, {'path': '/explicit.md', 'sha256': 'a' * 64})
        self.assertEqual(len(cards), 2)
        self.assertIn('未验证 E2E', cards[0]['text'])
        for card in cards:
            for fragments in card['fragments'].values():
                for f in fragments:
                    self.assertEqual(f['text'], '\n'.join(body.splitlines()[f['start_line']-1:f['end_line']]))

    def test_scope_mentions_do_not_use_unrelated_result_text(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'case.md'
            source.write_text('## Case\n- 环境：PPU\n- 结果：未测 MetaX\n', encoding='utf-8')
            result = TOOL.search([source], context={'platform': 'MetaX'}, root=root)
            self.assertEqual(result['cards'][0]['context_checks']['platform']['status'], 'unconfirmed')
            source.write_text('## Case\n- 状态：reverted\n', encoding='utf-8')
            self.assertNotEqual(TOOL.read_source(source, root)[1]['sha256'], result['inputs'][0]['sha256'])

    def test_no_match_duplicates_and_symlink_escape(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / 'repo'
            root.mkdir()
            source = root / 'case.md'
            source.write_text('## Case\n- 状态：blocked\n', encoding='utf-8')
            self.assertEqual(TOOL.search([source], 'absent', root=root)['status'], 'no_match')
            with self.assertRaises(ValueError):
                TOOL.search([source, source], root=root)
            outside = root.parent / 'outside.md'
            outside.write_text('secret', encoding='utf-8')
            link = root / 'link.md'
            link.symlink_to(outside)
            with self.assertRaises(ValueError):
                TOOL.search([link], root=root)


if __name__ == '__main__':
    unittest.main()
