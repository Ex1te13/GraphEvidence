import unittest
from pathlib import Path

from evidence import read_case, build_graph
from graph_component import graph_payload, selected_edge, selected_node


class InteractiveGraphTests(unittest.TestCase):
    def test_payload_preserves_order_labels_and_hypotheses(self):
        case = read_case((Path(__file__).parents[1]/'tests/fixtures/legacy_case.json').read_bytes())
        nodes, edges = build_graph(case)
        data = graph_payload(nodes, edges, 2)
        self.assertEqual(len(data['edges']), 33)
        self.assertEqual(data['selected'], 2)
        self.assertEqual(sum(e['hypothesis'] for e in data['edges']), 0)
        self.assertEqual(data['edges'][2]['id'], 2)
        file_data = graph_payload([{'id':'file','type':'file','label':r'C:\Windows\Temp\kl.txt'}], [], None)
        self.assertEqual(file_data['nodes'][0]['display_label'], 'kl.txt')
        self.assertEqual(file_data['nodes'][0]['label'], r'C:\Windows\Temp\kl.txt')

    def test_groups_are_backgrounds_around_one_ordinary_graph(self):
        nodes = [
            {'id':'e1','type':'event','label':'Запуск','details':{}},
            {'id':'exe','type':'software','label':'Программа','details':{}},
            {'id':'log','type':'record','label':'Журнал','details':{}},
            {'id':'e2','type':'event','label':'Сетевой обмен','details':{}},
        ]
        edges = [
            {'id':'r1','source':'exe','target':'e1','action':'запущена на','basis':'reported','relation':'causal'},
            {'id':'r2','source':'e1','target':'e2','action':'раньше','relation':'before','basis':'reported'},
            {'id':'r3','source':'e2','target':'log','action':'оставил запись','basis':'analysis'},
        ]
        groups = [{'id':'execution','title':'Запуск','node_ids':['e1','exe']},
                  {'id':'network','title':'Сетевые следы','node_ids':['e2','log']}]
        data = graph_payload(nodes, edges, None, {'groups':groups})
        self.assertTrue(data['grouped'])
        self.assertEqual(len(data['nodes']), 4)
        self.assertEqual(len({node['reference'] for node in data['nodes']}), 4)
        self.assertEqual(len(data['edges']), 3)
        self.assertEqual([edge['reference'] for edge in data['edges']], ['r1','r2','r3'])
        self.assertEqual([box['title'] for box in data['groups']], ['Запуск','Сетевые следы'])
        positions = {node['reference']: data['positions'][node['id']] for node in data['nodes']}
        self.assertEqual(len({(p['x'],p['y']) for p in positions.values()}), 4)
        self.assertLess(positions['e1']['x'], positions['e2']['x'])
        self.assertEqual(data['edges'][1]['relation'], 'before')

    def test_filtered_groups_compact_around_visible_vertices(self):
        nodes = [{'id':'a','type':'event','label':'A'}, {'id':'c','type':'file','label':'C'}]
        groups = [{'id':'one','title':'Первый этап','node_ids':['a']},
                  {'id':'empty','title':'Пустой','node_ids':['gone']},
                  {'id':'three','title':'Третий этап','node_ids':['c']}]
        positions, boxes, columns = __import__('graph_layout').grouped_positions(nodes,[],groups)
        self.assertEqual([box['id'] for box in boxes],['one','three'])
        self.assertEqual([column['title'] for column in columns],['Первый этап','Третий этап'])
        self.assertLess(positions[0]['x'],positions[1]['x'])

    def test_labels_are_plain_data_and_ids_are_distinct(self):
        nodes = [{'id':'n1','type':'user','label':'<img>'},{'id':'n2','type':'host','label':'<img>'}]
        data = graph_payload(nodes, [], None)
        self.assertEqual([n['id'] for n in data['nodes']], [0,1])
        self.assertEqual([n['reference'] for n in data['nodes']], ['n1','n2'])
        self.assertEqual(data['nodes'][0]['label'],'<img>')

    def test_selection_validates_bounds_and_repeated_messages(self):
        self.assertEqual(selected_edge({'edge':2,'nonce':'a'},None,3),(2,'a'))
        for value,last in [(None,None),({'edge':2,'nonce':'a'},'a'),({'edge':-1,'nonce':'a'},None),({'edge':3,'nonce':'a'},None),({'edge':'1','nonce':'a'},None),({'edge':True,'nonce':'a'},None)]:
            self.assertIsNone(selected_edge(value,last,3))

class GroupMembershipTests(unittest.TestCase):
    def test_background_membership_uses_visible_node_indices_after_filter(self):
        nodes=[{'id':'second','type':'event','label':'B'}, {'id':'first','type':'event','label':'A'}]
        groups=[{'id':'g','title':'Group','node_ids':['first','hidden','second']}]
        full=graph_payload(nodes,[],None,{'groups':groups})
        self.assertEqual(full['groups'][0]['node_ids'],[1,0])
        filtered=graph_payload(nodes[1:],[],None,{'groups':groups})
        self.assertEqual(filtered['groups'][0]['node_ids'],[0])
        self.assertEqual(filtered['nodes'][0]['reference'],'first')
