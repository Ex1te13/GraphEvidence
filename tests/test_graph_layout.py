import unittest

from graph_layout import layout_positions, grouped_positions


class LayoutTests(unittest.TestCase):
    def test_chain_follows_direction_without_zigzags(self):
        positions = layout_positions(4, [(0, 1), (1, 2), (2, 3)])
        self.assertEqual(len({p['y'] for p in positions}), 1)
        self.assertEqual([p['x'] for p in positions], sorted(p['x'] for p in positions))
        self.assertEqual(len({p['x'] for p in positions}), 4)

    def test_branch_and_shortcut_keep_all_edges_rightward(self):
        edges = [(0, 1), (1, 2), (1, 3), (2, 3), (2, 4)]
        positions = layout_positions(5, edges)
        for source, target in edges:
            self.assertLess(positions[source]['x'], positions[target]['x'])
        self.assertEqual(positions[3]['x'], positions[4]['x'])
        self.assertGreaterEqual(abs(positions[3]['y'] - positions[4]['y']), 140)

    def test_disconnected_components_do_not_interleave(self):
        positions = layout_positions(4, [(0, 2), (1, 3)])
        self.assertEqual(positions[0]['y'], positions[2]['y'])
        self.assertEqual(positions[1]['y'], positions[3]['y'])
        self.assertGreaterEqual(abs(positions[0]['y'] - positions[1]['y']), 140)

    def test_cycles_self_loops_and_isolates_have_distinct_positions(self):
        positions = layout_positions(5, [(0, 1), (1, 0), (1, 2), (3, 3)])
        self.assertEqual(len(positions), 5)
        self.assertEqual(len({(p['x'], p['y']) for p in positions}), 5)
        self.assertEqual(layout_positions(0, []), [])

    def test_group_dag_uses_edges_not_input_order_and_keeps_branches_level(self):
        nodes=[{'id':key,'type':'event','label':key} for key in ('branch_b','branch_a','root')]
        groups=[{'id':'phase','title':'Фаза','node_ids':['branch_b','branch_a','root']}]
        edges=[
            {'source':'root','target':'branch_a','relation':'causal'},
            {'source':'root','target':'branch_b','relation':'causal'},
        ]
        positions,boxes,_=grouped_positions(nodes,edges,groups)
        by_id={node['id']:point for node,point in zip(nodes,positions)}
        self.assertLess(by_id['root']['x'],by_id['branch_a']['x'])
        self.assertEqual(by_id['branch_a']['x'],by_id['branch_b']['x'])
        self.assertNotEqual(by_id['branch_a']['y'],by_id['branch_b']['y'])
        self.assertEqual(len(boxes),1)

    def test_group_dag_is_independent_of_edge_input_order(self):
        nodes=[{'id':key,'type':'event','label':key} for key in ('a','b','c')]
        groups=[{'id':'phase','title':'Фаза','node_ids':['c','b','a']}]
        forward=[{'source':'a','target':'b','relation':'causal'}, {'source':'b','target':'c','relation':'causal'}]
        reverse=list(reversed(forward))
        first=grouped_positions(nodes,forward,groups)[0]
        second=grouped_positions(nodes,reverse,groups)[0]
        self.assertEqual(first,second)
        self.assertLess(first[0]['x'],first[1]['x'])
        self.assertLess(first[1]['x'],first[2]['x'])
