import copy
import json
import unittest
from pathlib import Path
from evidence import read_case

ROOT=Path(__file__).parents[1]

class ReadableCaseTests(unittest.TestCase):
    def test_story_is_visible_without_unexplained_filenames(self):
        case=read_case((ROOT/'tests/fixtures/legacy_case.json').read_bytes())
        self.assertNotIn('views',case)
        self.assertEqual(len(case['nodes']),16)
        self.assertEqual(len(case['edges']),33)
        self.assertNotIn('timeline',case)
        self.assertNotIn('rows',case)
        self.assertEqual(sum(n['type']=='event' for n in case['nodes']),7)
        self.assertTrue(all(node['details']['title'].endswith('?') for node in case['nodes']))
        for node in case['nodes']:
            if node['type']=='event':self.assertNotIn('.dll',node['label'])
            self.assertNotIn('MD5',node['label'])
        self.assertEqual(sum(e.get('role')=='explanation' for e in case['edges']),0)
        self.assertTrue(all(e['timestamp'] is None for e in case['edges']))
        self.assertIn('command.txt',json.dumps(case,ensure_ascii=False))
        self.assertIn('cef6c2aa78ff69d894903e41a3308452',json.dumps(case))

    def test_node_evidence_and_edge_fields_are_validated(self):
        original=json.loads((ROOT/'tests/fixtures/legacy_case.json').read_text(encoding='utf-8'))
        read_case(json.dumps(original).encode())
        mutations=[
            lambda c:c['nodes'][0]['details']['evidence'][0].update(source_id='missing'),
            lambda c:c['nodes'][0]['details'].update(basis='confirmed'),
            lambda c:c['edges'][0].update(role='explanation'),
            lambda c:c['groups'][0]['node_ids'].append('missing'),
        ]
        for mutate in mutations:
            case=copy.deepcopy(original);mutate(case)
            with self.assertRaises(ValueError):read_case(json.dumps(case).encode())

    def test_search_finds_technical_names_inside_explanations(self):
        from evidence import filter_edges
        case=read_case((ROOT/'tests/fixtures/legacy_case.json').read_bytes())
        for query in ('tv.dll','YARA','command.txt','cef6c2aa78ff69d894903e41a3308452'):
            with self.subTest(query=query):self.assertTrue(filter_edges(case,query=query))
