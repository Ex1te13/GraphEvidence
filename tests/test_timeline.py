import unittest
from pathlib import Path
from evidence import read_case
from graph_component import graph_payload

ROOT=Path(__file__).parents[1]
class TimelineTests(unittest.TestCase):
    def test_incident_is_one_graph_with_groups_around_original_vertices(self):
        case=read_case((ROOT/'data/triangulation.json').read_bytes())
        nodes,edges=case['nodes'],case['edges']
        data=graph_payload(nodes,edges,None,{'groups':case['groups']})
        self.assertTrue(data['grouped'])
        self.assertEqual(len(data['nodes']),len(nodes))
        self.assertEqual(len(data['edges']),len(edges))
        self.assertEqual({node['reference'] for node in data['nodes']},{node['id'] for node in nodes})
        self.assertEqual([edge['reference'] for edge in data['edges']],[edge['id'] for edge in edges])
        positions={node['reference']:data['positions'][node['id']] for node in data['nodes']}
        groups={key:group['id'] for group in case['groups'] for key in group['node_ids']}
        for edge in edges:
            if edge.get('relation')=='before' and groups[edge['source']] != groups[edge['target']]:
                self.assertLess(positions[edge['source']]['x'],positions[edge['target']]['x'])
