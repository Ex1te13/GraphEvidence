import copy
import json
import unittest
from datetime import datetime, timezone
from pathlib import Path

from evidence import read_case, filter_edges, build_graph, parse_time

ROOT = Path(__file__).parents[1]


def example():
    case = json.loads((ROOT / 'tests/fixtures/legacy_case.json').read_text(encoding='utf-8'))
    case.pop('views', None)
    case.pop('rows', None)
    case.pop('timeline', None)
    return case


def encoded(case):
    return json.dumps(case, ensure_ascii=False).encode('utf-8')


class JsonCaseTests(unittest.TestCase):
    def test_obsolete_layout_fields_are_rejected(self):
        for field in ('views', 'rows', 'timeline', 'stages'):
            case = example()
            case[field] = []
            with self.assertRaisesRegex(ValueError, 'Неверные поля'):
                read_case(encoded(case))
        case = example()
        case['edges'][-1]['stage_id'] = 'old'
        with self.assertRaises(ValueError):
            read_case(encoded(case))

    def test_roundtrip_preserves_sources_ids_null_times_and_multiple_evidence(self):
        original = json.loads((ROOT / 'tests/fixtures/legacy_case.json').read_text(encoding='utf-8'))
        original['edges'][0]['evidence'].append({'source_id':'securelist','locator':'Другой абзац','limitation':'Проверка сохранения нескольких оснований'})
        self.assertEqual(read_case(encoded(original)), original)
        self.assertEqual(read_case(encoded(read_case(encoded(original)))), original)

    def test_validation(self):
        mutations = [
            lambda c: c['nodes'].append(copy.deepcopy(c['nodes'][0])),
            lambda c: c['edges'][0].update(source='missing'),
            lambda c: c['edges'][0]['evidence'][0].update(source_id='missing'),
            lambda c: c['edges'][0].update(basis='certain'),
            lambda c: c['edges'][0].update(timestamp=''),
            lambda c: c['edges'][0].update(timestamp='2026-01-12T09:00:00'),
            lambda c: c['nodes'][0].update(type='alien'),
            lambda c: c['nodes'][0].update(label=23),
            lambda c: c.update(synthetic='false'),
            lambda c: c['sources'][0].update(url='javascript:alert(1)'),
            lambda c: c['sources'][0].update(url='https://example.org:8O/file'),
            lambda c: c['sources'][0].update(url='https://example.org:65536/file'),
            lambda c: c['edges'][0].update(evidence=[]),
            lambda c: c['edges'][0].update(unrecognized='must not be lost'),
            lambda c: c['nodes'][0].update(id=''),
            lambda c: c['edges'][0].pop('timestamp'),
            lambda c: c.update(edges=[c['edges'][0]] * 1001),
        ]
        for mutation in mutations:
            case = example()
            mutation(case)
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                read_case(encoded(case))
        for value in [b'[]', b'null', b'{', b'\xff', b'{"title":"a","title":"b"}', b'{"x":NaN}', b'x' * (2*1024*1024+1)]:
            with self.subTest(value=value[:30]), self.assertRaises(ValueError):
                read_case(value)

    def test_unknown_times_and_filters_do_not_invent_dates(self):
        case = example()
        for edge in case['edges']:
            edge['timestamp'] = '2026-01-12T09:00:00Z'
        case['edges'][0]['timestamp'] = None
        case = read_case(encoded(case))
        self.assertEqual(len(filter_edges(case)), 33)
        start = datetime(2026,1,12,9,tzinfo=timezone.utc)
        self.assertEqual(len(filter_edges(case,start=start)), 32)
        self.assertEqual(filter_edges(case,query='['), [])
        # Две связи найдены по вершинам, ещё одна по подписи самой стрелки.
        self.assertEqual(len(filter_edges(case,query='ПОЛУЧИЛИ КОНТРОЛЬ')), 4)
        with self.assertRaises(ValueError):
            filter_edges(case,start=datetime(2027,1,1,tzinfo=timezone.utc),end=start)

    def test_graph_retains_independent_edges_and_isolated_nodes(self):
        case = example()
        case['nodes'].append({'id':'isolated','type':'host','label':'isolated'})
        nodes, edges = build_graph(case)
        self.assertEqual(len(nodes), 17)
        self.assertEqual(len(edges), 33)
        subset = filter_edges(case, query='Программа читает')
        nodes, edges = build_graph(case, subset)
        self.assertEqual(len(nodes), 7)
        self.assertEqual(len(edges), 6)
        self.assertEqual(build_graph(case, []), ([], []))

    def test_overflow_is_a_validation_error(self):
        for value in ['0001-01-01T00:00:00+01:00','9999-12-31T23:59:59-01:00']:
            with self.assertRaises(ValueError):
                parse_time(value)

    def test_atmitch_provenance(self):
        case = read_case((ROOT/'tests/fixtures/legacy_case.json').read_bytes())
        self.assertEqual(len(case['edges']), 33)
        self.assertTrue(all(edge['timestamp'] is None for edge in case['edges']))
        self.assertEqual(case['sources'][0]['published'],'2017-04-04')
        self.assertTrue(all(edge['evidence'][0]['locator'] for edge in case['edges']))
        self.assertIn('cef6c2aa78ff69d894903e41a3308452', json.dumps(case))
        self.assertIn('Dispense success', json.dumps(case))
