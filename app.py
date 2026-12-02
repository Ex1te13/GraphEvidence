import json
from html import escape
from hashlib import sha256
from pathlib import Path

import streamlit as st

from evidence import BASIS, TYPES, build_graph, filter_edges, filter_nodes, parse_time, read_case, edge_time, matching_node
from graph_component import cleared_selection, interactive_graph, selected_edge, selected_node

ROOT = Path(__file__).parent
st.set_page_config(page_title='Граф цифровых доказательств', page_icon='🔎', layout='wide', initial_sidebar_state='collapsed')
st.html('<style>' + (ROOT / 'style.css').read_text(encoding='utf-8') + '</style>')
st.title('Граф цифровых доказательств')


def reset_filters():
    for key in ('query', 'start', 'end'):
        st.session_state[key] = ''
    for key in ('edge', 'pending_graph_edge', 'pending_inspect_node'):
        st.session_state.pop(key, None)


def reset_view():
    reset_filters()
    st.session_state.pop('node', None)
    st.session_state.pop('inspect_kind', None)


def inspect_node():
    st.session_state['inspect_kind'] = 'node'
    st.session_state['cleared'] = False


def inspect_edge():
    st.session_state['inspect_kind'] = 'edge'
    st.session_state['cleared'] = False


def clear_selection():
    """Снять выделение: граф снова показывается целиком, без подсветки."""
    for key in ('pending_graph_edge', 'pending_inspect_node', 'inspect_kind'):
        st.session_state.pop(key, None)
    st.session_state['node'] = None
    st.session_state['edge'] = None
    st.session_state['cleared'] = True


def load_builtin(name):
    st.session_state.pop('view', None)
    st.session_state['builtin'] = name
    st.session_state['upload_version'] = st.session_state.get('upload_version', 0) + 1
    reset_view()


def select_upload():
    st.session_state.pop('view', None)
    st.session_state['builtin'] = None
    reset_view()


with st.sidebar:
    st.header('Данные')
    st.button('Триангуляция: заражение iPhone', key='triangulation', on_click=load_builtin, args=('triangulation',), use_container_width=True, type='primary')
    with st.expander('Загрузить свой JSON'):
        upload = st.file_uploader('Загрузить JSON', type=['json'], key=f'upload_{st.session_state.get("upload_version", 0)}', on_change=select_upload)
        st.caption('Действия, следы, связи и источники. UTF-8, до 2 МБ.')

builtin = st.session_state.get('builtin', 'triangulation')
if upload is not None:
    data = upload.getvalue()
elif builtin == 'triangulation':
    data = (ROOT / 'data' / f'{builtin}.json').read_bytes()
else:
    st.info('Откройте разбор заражения iPhone или загрузите свой JSON.')
    with st.expander('Структура файла'):
        st.code('title, description, synthetic, sources[], nodes[], edges[]', language=None)
        st.write('Связи используют ID узлов, основания — ID источников. timestamp: null означает неизвестное время. Скачайте встроенный кейс как образец.')
    st.stop()

try:
    case = read_case(data)
except ValueError as error:
    st.error('Не удалось загрузить кейс.')
    st.text(str(error))
    st.stop()

st.html('<div class="case-heading">' + escape(case['title']) + '</div>')
st.text(case['description'])

view_case = case
if case['synthetic']:
    st.info('Синтетические данные: тестовый набор, не материалы реального расследования.')
with st.sidebar:
    st.download_button('Скачать JSON кейса', data, file_name='case.json', mime='application/json', use_container_width=True)
    st.divider()
    st.header('Фильтры')
    query = st.text_input('Поиск по графу', key='query', placeholder='Процесс, CVE, файл или домен')
    st.caption('Поиск учитывает названия, пояснения и сведения в карточках, а также подписи стрелок.')
    unknown = sum(edge_time(view_case,edge) is None for edge in view_case['edges'])
    start_text = end_text = ''
    if unknown < len(view_case['edges']):
        start_text = st.text_input('Начало периода', key='start', placeholder='2022-09-13T10:04:00Z')
        end_text = st.text_input('Конец периода', key='end', placeholder='2022-09-13T10:06:00Z')
        st.caption('Границы включены. Пустое поле — без ограничения. Время — UTC.')
        if unknown:
            st.caption(f'Без времени: {unknown}. При заданном периоде эти связи исключаются.')
    elif view_case['edges']:
        st.caption('Точное время не указано. Фильтр периода недоступен.')
    st.button('Сбросить фильтры', on_click=reset_filters)

try:
    start = parse_time(start_text) if start_text.strip() else None
    end = parse_time(end_text) if end_text.strip() else None
    selected = filter_edges(view_case, start, end, query)
    matched_nodes = filter_nodes(view_case, start, end, query) if query.strip() else []
except ValueError as error:
    st.error('Не удалось применить фильтр.')
    st.text(str(error))
    st.stop()

filtered = bool(query.strip() or start is not None or end is not None)
nodes, edges = build_graph(view_case, selected if filtered else None, matched_nodes)
if not nodes and filtered:
    st.info('Ничего не найдено по выбранным фильтрам. Измените поиск или период.')
elif not nodes:
    st.info('В кейсе пока нет сущностей и связей.')

st.caption(f'Вершин: {len(nodes)} · Связей: {len(edges)} из {len(case["edges"])}')

labels = {node['id']: node['label'] for node in case['nodes']}
edge_ids = [edge['id'] for edge in edges]
by_id = {edge['id']: edge for edge in edges}
source_by_id = {source['id']: source for source in case['sources']}
graph_key = sha256(data + json.dumps([[node['id'] for node in nodes], edge_ids]).encode()).hexdigest()
inspectable = {node['id']: node for node in nodes if node.get('details')}
search_match = matching_node(nodes, query)
search_token = (sha256(data).hexdigest(), query)
if st.session_state.pop('pending_clear', False):
    st.session_state['search_token'] = search_token
    clear_selection()
if (st.session_state.get('search_token') != search_token
        or (not st.session_state.get('cleared') and st.session_state.get('inspect_kind') != 'edge'
            and st.session_state.get('node') not in inspectable)):
    st.session_state['cleared'] = False
    st.session_state['search_token'] = search_token
    if search_match in inspectable:
        st.session_state['node'] = search_match
        inspect_node()
if 'pending_inspect_node' in st.session_state:
    pending_key, pending_id = st.session_state.pop('pending_inspect_node')
    if pending_key == graph_key and pending_id in inspectable:
        st.session_state['node'] = pending_id
        inspect_node()
if 'pending_graph_edge' in st.session_state:
    pending_key, pending_id = st.session_state.pop('pending_graph_edge')
    if pending_key == graph_key and pending_id in by_id:
        st.session_state['edge'] = pending_id
        inspect_edge()
active_kind = st.session_state.get('inspect_kind', None)
choice_node = None
choice_id = None
with st.sidebar.expander('Выбор с клавиатуры', expanded=not bool(inspectable)):
    if inspectable:
        if active_kind == 'edge':
            st.session_state['node'] = None
        elif st.session_state.get('node') not in inspectable:
            st.session_state.pop('node', None)
        node_names = {key: f"{i+1}. {node['details']['title']}" for i, (key,node) in enumerate(inspectable.items())}
        choice_node = st.selectbox('Вершина для проверки', list(inspectable), format_func=node_names.get, key='node', on_change=inspect_node, index=0 if active_kind=='node' else None, placeholder='Выберите вершину')
    if edges:
        if inspectable and active_kind == 'node':
            st.session_state['edge'] = None
        elif st.session_state.get('edge') not in by_id:
            st.session_state.pop('edge', None)
        edge_names = {edge['id']: f"{i+1}. {labels[edge['source']]} → {labels[edge['target']]}: {edge['action']}" for i, edge in enumerate(edges)}
        choice_id = st.selectbox('Связь для проверки', edge_ids, format_func=edge_names.get, key='edge', on_change=inspect_edge, index=None, placeholder='Выберите стрелку')
inspect_kind = st.session_state.get('inspect_kind', None)
render_context = {'groups': case.get('groups', []), 'inspected_node': choice_node if inspect_kind == 'node' else None, 'focus': search_match}
st.caption('Перетаскивайте поле и вершины. Нажмите вершину или стрелку, чтобы открыть подробности и источник. Кнопки PNG и SVG сохраняют весь граф картинкой.')

if len(nodes) > 80 or len(edges) > 150:
    st.warning('Более 80 сущностей или 150 связей. Сузьте фильтры; полный кейс доступен в JSON ниже.')
elif nodes:
    index = edge_ids.index(choice_id) if choice_id and inspect_kind == 'edge' else None
    value = interactive_graph(nodes, edges, index, key='graph_' + graph_key, context=render_context)
    clear_nonce = cleared_selection(value, st.session_state.get('last_graph_nonce'))
    if clear_nonce is not None:
        st.session_state['last_graph_nonce'] = clear_nonce
        st.session_state['pending_clear'] = True
        st.rerun()
    node_choice = selected_node(value, st.session_state.get('last_graph_nonce'), nodes)
    if node_choice is not None:
        node_id, nonce = node_choice
        st.session_state['last_graph_nonce'] = nonce
        st.session_state['pending_inspect_node'] = (graph_key, node_id)
        st.rerun()
    choice = selected_edge(value, st.session_state.get('last_graph_nonce'), len(edges))
    if choice is not None:
        chosen_index, nonce = choice
        st.session_state['last_graph_nonce'] = nonce
        st.session_state['pending_graph_edge'] = (graph_key, edge_ids[chosen_index])
        st.rerun()

with st.container(border=True):
    evidence_items = []
    if choice_node is not None and inspect_kind == 'node':
        detail = inspectable[choice_node]['details']
        st.html('<h3>' + escape(detail['title']) + '</h3>')
        st.caption('Тип вершины: ' + TYPES[inspectable[choice_node]['type']])
        st.text(detail['text'])
        if 'timestamp' in inspectable[choice_node]:
            timestamp=inspectable[choice_node]['timestamp']
            time_label = 'Время события: ' if inspectable[choice_node]['type']=='event' else 'Время опубликованной записи: '
            st.caption(time_label + (parse_time(timestamp).isoformat() if timestamp else 'не опубликовано'))
        evidence_items = detail['evidence']
        basis = detail['basis']
    elif choice_id is not None:
        edge = by_id[choice_id]
        st.subheader('Что означает эта стрелка?')
        st.text(f"{labels[edge['source']]} → {labels[edge['target']]}: {edge['action']}")
        timestamp=edge_time(case,edge)
        st.caption(('Время связи: ' if edge['timestamp'] else 'Время связанного события: ') + (timestamp.isoformat() if timestamp else 'не опубликовано'))
        evidence_items = edge['evidence']
        basis = edge['basis']
    else:
        st.caption('Нажмите вершину или стрелку на графе, чтобы увидеть пояснение и источник.')
    if evidence_items:
        st.button('Снять выделение и вернуться ко всему графу', on_click=clear_selection, key='clear_selection')
        st.markdown(f'**Основание: {BASIS[basis]}**')
        for i, evidence in enumerate(evidence_items):
            if i:
                st.divider()
            source = source_by_id[evidence['source_id']]
            if evidence.get('quote'):
                st.code(evidence['quote'], language=None)
            st.text(evidence['limitation'])
            with st.expander('Где это сказано в источнике'):
                st.text(source['title'])
                st.text(evidence['locator'])
                if source.get('author'):
                    st.text(source['author'])
                if source.get('published'):
                    st.text('Дата публикации: ' + source['published'])
                if source.get('url'):
                    st.link_button('Открыть источник', source['url'])

with st.expander('Полный JSON кейса'):
    st.json(case, expanded=False)
st.caption('Сплошная тёмная связь описана в источнике, фиолетовая — вывод по опубликованным сведениям, пунктирная — гипотеза. Неизвестное время не подменяется датой публикации.')
