from pathlib import Path

import streamlit.components.v1 as components

from evidence import TYPES, parse_time
from graph_layout import layout_positions, grouped_positions

COLORS = {'user': '#006D77', 'host': '#475569', 'ip': '#9A4B16', 'file': '#7047A3', 'artifact': '#475569', 'report': '#006D77', 'hash': '#9A4B16', 'step': '#2457D6', 'actor':'#475569', 'software':'#7047A3', 'device':'#006D77', 'record':'#9A4B16', 'method':'#475569', 'event':'#2457D6'}
_component = components.declare_component('evidence_graph', path=str(Path(__file__).with_name('graph_component')))


def node_kind(node):
    """Подпись в шапке карточки: тип вершины и, для действий, известное время."""
    kind = TYPES[node['type']]
    timestamp = node.get('timestamp')
    if node['type'] == 'event':
        return parse_time(timestamp).strftime('%Y-%m-%d %H:%M:%S UTC') if timestamp else 'Время не установлено'
    if timestamp:
        # В шапке мало места: тип и время суток; полная дата — в подсказке и карточке под графом.
        return kind + ' · ' + parse_time(timestamp).strftime('%H:%M:%S')
    return kind


def graph_payload(nodes, edges, selected, context=None):
    context = context or {}
    groups = context.get('groups', [])
    grouped = bool(groups)
    ids = {node['id']: i for i, node in enumerate(nodes)}
    if grouped:
        positions, boxes, _ = grouped_positions(nodes, edges, groups)
    else:
        positions = layout_positions(len(nodes), [(ids[edge['source']], ids[edge['target']]) for edge in edges])
        boxes = []
    return {
        'groups': [{**box, 'node_ids': [ids[key] for key in box['node_ids']]} for box in boxes],
        'grouped': grouped,
        'positions': positions,
        'nodes': [{
            'id': ids[node['id']],
            'reference': node['id'],
            'inspectable': bool(node.get('details')),
            'description': node.get('description', ''),
            'label': node['label'],
            'display_label': node['label'].replace(chr(92), '/').rsplit('/', 1)[-1] if node['type'] == 'file' else node['label'],
            'type': node['type'],
            'kind': node_kind(node),
            'time': node.get('timestamp') or '',
            'color': COLORS[node['type']],
        } for node in nodes],
        'edges': [{
            'id': i,
            'reference': edge['id'],
            'source': ids[edge['source']],
            'target': ids[edge['target']],
            'label': edge['action'],
            'relation': edge.get('relation', 'related'),
            'basis': edge['basis'],
            'hypothesis': edge['basis'] == 'hypothesis',
        } for i, edge in enumerate(edges)],
        'selected': selected,
        'inspected_node': ids.get(context.get('inspected_node')),
    }


def selected_edge(value, last_nonce, count):
    if not isinstance(value, dict):
        return None
    index, nonce = value.get('edge'), value.get('nonce')
    if type(index) is not int or not 0 <= index < count or not isinstance(nonce, str) or not nonce or nonce == last_nonce:
        return None
    return index, nonce


def cleared_selection(value, last_nonce):
    """Nonce запроса «снять выделение» из графа или None."""
    if not isinstance(value, dict) or value.get('clear') is not True:
        return None
    nonce = value.get('nonce')
    if not isinstance(nonce, str) or not nonce or nonce == last_nonce:
        return None
    return nonce


def selected_node(value, last_nonce, nodes):
    if not isinstance(value, dict):
        return None
    nonce = value.get('nonce')
    if not isinstance(nonce, str) or not nonce or nonce == last_nonce:
        return None
    reference = value.get('reference')
    if isinstance(reference, str):
        node_id = reference
    else:
        index = value.get('node')
        if type(index) is not int or not 0 <= index < len(nodes):
            return None
        node_id = nodes[index]['id']
    if not any(node['id'] == node_id and node.get('details') for node in nodes):
        return None
    return node_id, nonce


def interactive_graph(nodes, edges, selected, key, context=None):
    return _component(data=graph_payload(nodes, edges, selected, context), key=key, default=None)
