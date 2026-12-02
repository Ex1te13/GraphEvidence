import unittest
from pathlib import Path
from evidence import read_case
from graph_component import graph_payload

class CurrentCaseTests(unittest.TestCase):
    def test_whole_case_is_connected_and_preserved_in_renderer(self):
        case=read_case((Path(__file__).parents[1]/'data/triangulation.json').read_bytes())
        ids={n['id'] for n in case['nodes']}
        actions={n['id'] for n in case['nodes'] if n['type']=='event'}
        causal=[e for e in case['edges'] if e.get('relation')=='causal']
        # Цепочка действий: 20 действий и 19 причинных переходов, без изменений.
        self.assertEqual((len(actions),len(causal)),(20,19))
        self.assertTrue(all(e['source'] in actions and e['target'] in actions for e in causal))
        # Следы подключены к действиям только связью evidence и не участвуют в причинности.
        for e in case['edges']:
            if e.get('relation')!='causal':
                self.assertEqual(e['relation'],'evidence')
                self.assertNotIn(e['source'],actions)
                self.assertIn(e['target'],actions)
        traced=[n for n in case['nodes'] if n['type']!='event']
        self.assertTrue(traced)
        self.assertTrue(all(n['timestamp'] is None or n['timestamp'].startswith('2022-09-13') for n in traced))
        self.assertTrue(all(e['action'] not in ('затем','раньше') for e in case['edges']))
        assigned=[key for group in case['groups'] for key in group['node_ids']]
        self.assertCountEqual(assigned,ids)
        reached={next(iter(ids))}
        for _ in ids:
            for edge in case['edges']:
                if edge['source'] in reached or edge['target'] in reached:
                    reached.update((edge['source'],edge['target']))
        self.assertEqual(reached,ids)
        data=graph_payload(case['nodes'],case['edges'],None,{'groups':case['groups']})
        self.assertCountEqual([n['reference'] for n in data['nodes']],ids)
        self.assertCountEqual([e['reference'] for e in data['edges']],[e['id'] for e in case['edges']])
        for edge in data['edges']:
            if edge['relation']!='causal':
                continue
            source,target=data['positions'][edge['source']],data['positions'][edge['target']]
            # Стрелка идёт вправо или на следующую строку переноса, но не назад.
            self.assertTrue(target['x']>source['x'] or target['y']>source['y']+200,edge['reference'])
        self.assertFalse(any('::' in n['reference'] for n in data['nodes']))
