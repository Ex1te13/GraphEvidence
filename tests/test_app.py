import io
import json
import unittest
from pathlib import Path
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from evidence import read_case

ROOT = Path(__file__).parents[1]
APP = ROOT / 'app.py'

class Upload(io.BytesIO):
    name = 'case.json'

def fixture():
    ev = [{'source_id':'source', 'locator':'Test row', 'limitation':'Test fixture only'}]
    nodes = [
        {'id':key,'type':'event' if key!='file' else 'file','label':label,
         **({'timestamp':time} if key!='file' else {}),
         'details':{'title':label,'text':label,'basis':'reported','evidence':ev}}
        for key,label,time in [('start','Запись сообщения','2022-09-13T10:04:11Z'),
                              ('next','Запись активности','2022-09-13T10:05:14Z'),
                              ('file','Вложение',None)]
    ]
    return {'title':'Тест графа','description':'Тестовые данные','synthetic':True,
            'sources':[{'id':'source','title':'Test'}], 'nodes':nodes,
            'edges':[{'id':key,'source':a,'target':b,'action':action,'basis':'reported',
                      'timestamp':time,'evidence':ev,'relation':relation}
                     for key,a,b,action,time,relation in [
                         ('order','start','next','раньше','2022-09-13T10:05:14Z','before'),
                         ('artifact','file','start','связано','2022-09-13T10:04:11Z','evidence')]],
            'groups':[{'id':'one','title':'Получение','node_ids':['start','file']},
                      {'id':'two','title':'Активность','node_ids':['next']}]}

def payload(app):
    return json.loads(app.get('component_instance')[0].proto.json_args)['data']

class AppTests(unittest.TestCase):
    def test_builtin_opens_whole_new_case(self):
        case=read_case((ROOT/'data/triangulation.json').read_bytes())
        app=AppTest.from_file(str(APP)).run()
        self.assertFalse(app.exception)
        self.assertEqual(len(payload(app)['nodes']),len(case['nodes']))
        self.assertEqual(len(payload(app)['edges']),len(case['edges']))
        self.assertIsNone(app.selectbox(key='node').value)
        self.assertNotIn('event_scope',[item.key for item in app.selectbox])
        last=case['nodes'][-1]
        app.selectbox(key='node').select(last['id']).run()
        self.assertTrue(any(last['details']['text'] == item.value for item in app.text))
        self.assertEqual(len(payload(app)['nodes']),len(case['nodes']))

    def run_case(self,case):
        return patch('streamlit.file_uploader',return_value=Upload(json.dumps(case).encode()))

    def test_one_graph_preserves_every_vertex_and_cross_group_edge(self):
        case=fixture()
        with self.run_case(case):
            app=AppTest.from_file(str(APP)).run()
            self.assertFalse(app.exception)
            p=payload(app)
            self.assertCountEqual([n['reference'] for n in p['nodes']],['start','next','file'])
            self.assertCountEqual([e['reference'] for e in p['edges']],['order','artifact'])
            self.assertNotIn('event_scope',[s.key for s in app.selectbox])
            app.selectbox(key='node').select('start').run()
            self.assertEqual(len(payload(app)['nodes']),3)
            self.assertEqual(len(payload(app)['edges']),2)

    def test_search_selects_matching_object_and_reset_restores_whole_graph(self):
        with self.run_case(fixture()):
            app=AppTest.from_file(str(APP)).run()
            app.text_input(key='query').set_value('Вложение').run()
            self.assertEqual(app.selectbox(key='node').value,'file')
            self.assertEqual(len(payload(app)['edges']),1)
            app.text_input(key='query').set_value('').run()
            self.assertEqual(len(payload(app)['nodes']),3)
            self.assertFalse(app.exception)

    def test_time_filter_and_invalid_time(self):
        with self.run_case(fixture()):
            app=AppTest.from_file(str(APP)).run()
            app.text_input(key='start').set_value('2022-09-13T10:05:00Z').run()
            self.assertEqual([e['reference'] for e in payload(app)['edges']],['order'])
            app.text_input(key='start').set_value('bad').run()
            self.assertTrue(app.error)
            self.assertFalse(app.exception)

    def test_node_and_edge_inspectors_remain_independent(self):
        with self.run_case(fixture()):
            app=AppTest.from_file(str(APP)).run()
            app.selectbox(key='edge').select('order').run()
            self.assertIsNone(app.selectbox(key='node').value)
            app.selectbox(key='node').select('start').run()
            self.assertIsNone(app.selectbox(key='edge').value)
            self.assertFalse(app.exception)

    def test_empty_and_isolated_nodes(self):
        case=fixture()
        case['edges']=[]
        with self.run_case(case):
            app=AppTest.from_file(str(APP)).run()
            self.assertEqual(len(payload(app)['nodes']),3)
            self.assertFalse(app.exception)
        case['nodes']=[]
        case['groups']=[]
        with self.run_case(case):
            app=AppTest.from_file(str(APP)).run()
            self.assertFalse(app.exception)

    def test_invalid_group_is_reported_without_crashing(self):
        case=fixture()
        case['groups'][1]['node_ids'].append('file')
        with self.run_case(case):
            app=AppTest.from_file(str(APP)).run()
            self.assertTrue(app.error)
            self.assertFalse(app.exception)

class SearchTests(unittest.TestCase):
    def test_search_finds_isolated_vertex_and_arrow_caption(self):
        from evidence import filter_edges, filter_nodes, build_graph
        case=fixture()
        case['edges'][1]['action']='уникальная подпись стрелки'
        self.assertEqual([e['id'] for e in filter_edges(case,query='уникальная подпись')],['artifact'])
        case['edges']=[]
        nodes,edges=build_graph(case,filter_edges(case,query='Вложение'),filter_nodes(case,query='Вложение'))
        self.assertEqual([n['id'] for n in nodes],['file'])
        self.assertEqual(edges,[])

    def test_card_header_shows_type_and_known_time(self):
        from graph_component import graph_payload
        case=fixture()
        case['edges'][0]['basis']='analysis'
        data=graph_payload(case['nodes'],case['edges'],None,{'groups':case['groups']})
        kinds={n['reference']:n['kind'] for n in data['nodes']}
        self.assertEqual(kinds['start'],'2022-09-13 10:04:11 UTC')
        self.assertEqual(kinds['file'],'Файл')
        self.assertEqual([e['basis'] for e in data['edges']],['analysis','reported'])


class ClearSelectionTests(unittest.TestCase):
    def test_clear_message_is_validated(self):
        from graph_component import cleared_selection
        self.assertEqual(cleared_selection({'clear':True,'nonce':'a-1'},None),'a-1')
        self.assertIsNone(cleared_selection({'clear':True,'nonce':'a-1'},'a-1'))
        self.assertIsNone(cleared_selection({'edge':0,'nonce':'a-2'},None))
        self.assertIsNone(cleared_selection(None,None))

    def test_clear_button_returns_whole_graph_without_highlight(self):
        with patch('streamlit.file_uploader',return_value=Upload(json.dumps(fixture()).encode())):
            app=AppTest.from_file(str(APP)).run()
            app.selectbox(key='node').select('start').run()
            self.assertIsNotNone(payload(app)['inspected_node'])
            app.button(key='clear_selection').click().run()
            self.assertIsNone(payload(app)['inspected_node'])
            self.assertIsNone(payload(app)['selected'])
            self.assertIsNone(app.selectbox(key='node').value)
            self.assertEqual(len(payload(app)['nodes']),3)
            self.assertFalse(app.exception)
