import json
import unittest
from test_app import fixture
from evidence import read_case

class CausalValidationTests(unittest.TestCase):
    def test_causal_cycle_is_rejected(self):
        case=fixture()
        case['edges']=case['edges'][:1]
        case['edges'][0]['relation']='causal'
        case['edges'].append({**case['edges'][0], 'id':'back', 'source':'next', 'target':'start'})
        with self.assertRaises(ValueError):
            read_case(json.dumps(case).encode())

    def test_causal_edge_requires_action_endpoints(self):
        case=fixture()
        case['edges'][1]['relation']='causal'
        with self.assertRaises(ValueError):
            read_case(json.dumps(case).encode())

    def test_causal_edge_preserves_source_and_is_not_just_time_order(self):
        case=fixture()
        case['edges']=case['edges'][:1]
        case['edges'][0].update(relation='causal', action='полученный файл передан обработчику')
        self.assertEqual(read_case(json.dumps(case).encode())['edges'][0]['relation'],'causal')

    def test_hypothesis_keeps_its_evidence_and_dashed_flag(self):
        from graph_component import graph_payload
        case=fixture()
        case['edges']=case['edges'][:1]
        case['edges'][0].update(relation='causal',basis='hypothesis',action='предполагаемый запуск по совпадению пути')
        checked=read_case(json.dumps(case).encode())
        payload=graph_payload(checked['nodes'],checked['edges'],None)
        self.assertTrue(payload['edges'][0]['hypothesis'])
        self.assertEqual(checked['edges'][0]['evidence'],case['edges'][0]['evidence'])
