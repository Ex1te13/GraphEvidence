import ipaddress
import json
from datetime import datetime, timezone
from urllib.parse import urlsplit

TYPES = {'user': 'Пользователь', 'host': 'Компьютер', 'ip': 'IP-адрес', 'file': 'Файл', 'artifact': 'Артефакт', 'report': 'Публикация', 'hash': 'Хеш', 'step': 'Этап', 'actor': 'Участники', 'software': 'Программа', 'device': 'Оборудование', 'record': 'Запись', 'method': 'Метод', 'event': 'Действие'}
BASIS = {'reported': 'Сообщение исследователей', 'analysis': 'Вывод по опубликованным сведениям', 'hypothesis': 'Гипотеза', 'unspecified': 'Основание не классифицировано'}


def parse_time(value):
    try:
        result = datetime.fromisoformat(value.strip().replace('Z', '+00:00'))
        if result.tzinfo is None:
            raise ValueError('Укажите часовой пояс: Z или смещение, например +03:00.')
        return result.astimezone(timezone.utc)
    except OverflowError:
        raise ValueError('Время выходит за допустимый диапазон при переводе в UTC.') from None
    except ValueError as error:
        raise ValueError(f'Некорректное время ISO 8601: {error}') from None


def _object(value, required, optional=()):
    if not isinstance(value, dict) or not set(required) <= value.keys() or value.keys() - set(required) - set(optional):
        raise ValueError('Неверные поля объекта. Обязательные: ' + ', '.join(required))


def _text(value, field, maximum=4000):
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise ValueError(f'{field}: нужна непустая строка до {maximum} символов.')
    if any(ord(c) < 32 and c not in '\t\n\r' for c in value):
        raise ValueError(f'{field}: недопустимый управляющий символ.')
    try:
        value.encode('utf-8')
    except UnicodeEncodeError:
        raise ValueError(f'{field}: некорректный Unicode.') from None


def _items(value, name):
    if not isinstance(value, list) or len(value) > 1000:
        raise ValueError(f'{name}: нужен список, не более 1000 элементов.')


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'Повтор ключа JSON: {key}')
        result[key] = value
    return result


def _invalid_constant(value):
    raise ValueError(f'Недопустимое значение JSON: {value}')


def _evidence(items, source_ids):
    _items(items, 'evidence')
    if not items:
        raise ValueError('Нужно хотя бы одно основание evidence.')
    for evidence in items:
        _object(evidence, ('source_id', 'locator', 'limitation'), ('quote',))
        for field in evidence:
            _text(evidence[field], f'evidence.{field}')
        if evidence['source_id'] not in source_ids:
            raise ValueError('Основание ссылается на отсутствующий источник.')


def read_case(data):
    if len(data) > 2 * 1024 * 1024:
        raise ValueError('Размер JSON не должен превышать 2 МБ.')
    try:
        case = json.loads(data.decode('utf-8-sig'), object_pairs_hook=_unique_object, parse_constant=_invalid_constant)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError) as error:
        raise ValueError('Нужен корректный JSON в UTF-8.') from error
    _object(case, ('title', 'description', 'synthetic', 'sources', 'nodes', 'edges'), ('groups',))
    _text(case['title'], 'title', 200)
    _text(case['description'], 'description')
    if type(case['synthetic']) is not bool:
        raise ValueError('synthetic: нужно true или false.')
    ids = {}
    for name in ('sources', 'nodes', 'edges'):
        _items(case[name], name)
        ids[name] = set()
        for item in case[name]:
            if not isinstance(item, dict):
                raise ValueError(f'{name}: каждый элемент должен быть объектом.')
            _text(item.get('id'), f'{name}.id', 120)
            if item['id'] in ids[name]:
                raise ValueError(f'{name}: повтор id {item["id"]}')
            ids[name].add(item['id'])
    for source in case['sources']:
        _object(source, ('id', 'title'), ('url', 'author', 'published'))
        for field in source:
            _text(source[field], f'sources.{field}')
        if 'url' in source:
            try:
                url = urlsplit(source['url'])
                valid = url.scheme in ('http', 'https') and url.hostname and (url.port is None or 0 <= url.port <= 65535) and not url.username and not url.password and not any(c.isspace() for c in source['url'])
            except ValueError:
                valid = False
            if not valid:
                raise ValueError('sources.url: требуется HTTP(S) URL без логина и пароля.')
    for node in case['nodes']:
        _object(node, ('id', 'type', 'label'), ('description', 'details', 'timestamp'))
        if node.get('type') == 'event' and 'timestamp' not in node:
            raise ValueError('У события нужен timestamp: время или null.')
        if node.get('timestamp') is not None:
            _text(node['timestamp'], 'nodes.timestamp', 100)
            parse_time(node['timestamp'])
        if 'details' in node:
            detail = node['details']
            _object(detail, ('title', 'text', 'basis', 'evidence'))
            for field in ('title', 'text', 'basis'):
                _text(detail[field], f'details.{field}')
            if detail['basis'] not in BASIS:
                raise ValueError('Неизвестное основание details.basis.')
            _evidence(detail['evidence'], ids['sources'])
        if 'description' in node:
            _text(node['description'], 'nodes.description', 500)
        _text(node['type'], 'nodes.type', 30)
        _text(node['label'], 'nodes.label', 500)
        if node['type'] not in TYPES:
            raise ValueError('Неизвестный тип сущности.')
        if node['type'] == 'ip':
            try:
                ipaddress.ip_address(node['label'])
            except ValueError:
                raise ValueError('Некорректный IP-адрес.') from None
    for edge in case['edges']:
        _object(edge, ('id', 'source', 'target', 'action', 'basis', 'timestamp', 'evidence'), ('relation',))
        if edge.get('relation', 'related') not in ('causal', 'before', 'agent', 'input', 'object', 'mechanism', 'result', 'evidence', 'related'):
            raise ValueError('Неизвестное отношение relation.')
        for field in ('source', 'target', 'action', 'basis'):
            _text(edge[field], f'edges.{field}', 500)
        if edge['source'] not in ids['nodes'] or edge['target'] not in ids['nodes']:
            raise ValueError('Связь ссылается на отсутствующий узел.')
        if edge['basis'] not in BASIS:
            raise ValueError('Неизвестное основание basis.')
        if edge['timestamp'] is not None:
            _text(edge['timestamp'], 'timestamp', 100)
            parse_time(edge['timestamp'])
        _evidence(edge['evidence'], ids['sources'])
    event_ids = {node['id'] for node in case['nodes'] if node['type']=='event'}
    pending = {key:set() for key in event_ids}
    node_by_id = {node['id']:node for node in case['nodes']}
    for edge in case['edges']:
        if edge.get('relation') in ('before', 'causal'):
            if edge['source'] not in event_ids or edge['target'] not in event_ids:
                raise ValueError('Причинная связь и порядок допустимы только между действиями.')
            first = node_by_id[edge['source']].get('timestamp')
            second = node_by_id[edge['target']].get('timestamp')
            if first is not None and second is not None and parse_time(first)>parse_time(second):
                raise ValueError('Направление связи противоречит времени действий.')
            pending[edge['target']].add(edge['source'])
    while pending:
        ready = {key for key, parents in pending.items() if not parents}
        if not ready:
            raise ValueError('Цикл между действиями: причинность и порядок должны быть ацикличны.')
        pending = {key:parents-ready for key,parents in pending.items() if key not in ready}
    if 'groups' in case:
        _items(case['groups'], 'groups')
        group_ids, assigned = set(), set()
        for group in case['groups']:
            _object(group, ('id', 'title', 'node_ids'))
            _text(group['id'], 'group.id', 200)
            _text(group['title'], 'group.title', 200)
            if group['id'] in group_ids:
                raise ValueError('Повтор ID группы.')
            group_ids.add(group['id'])
            _items(group['node_ids'], 'group.node_ids')
            for node_id in group['node_ids']:
                if not isinstance(node_id, str) or node_id not in ids['nodes'] or node_id in assigned:
                    raise ValueError('Вершина группы неизвестна или уже входит в группу.')
                assigned.add(node_id)
    return case


def node_search_text(node):
    detail = node.get('details', {})
    parts = [node['label'], node.get('description', ''), detail.get('title', ''), detail.get('text', '')]
    for evidence in detail.get('evidence', []):
        parts.extend(evidence.get(field, '') for field in ('locator', 'limitation', 'quote'))
    return ' '.join(parts).casefold()


def matching_node(nodes, query):
    query = query.strip().casefold()
    if not query:
        return None
    for matches in (lambda n: query == n['label'].casefold(),
                    lambda n: query in n['label'].casefold(),
                    lambda n: query in node_search_text(n)):
        found = next((node['id'] for node in nodes if matches(node)), None)
        if found is not None:
            return found
    return None


def edge_search_text(edge):
    parts = [edge['action']]
    for evidence in edge.get('evidence', []):
        parts.extend(evidence.get(field, '') for field in ('locator', 'limitation', 'quote'))
    return ' '.join(parts).casefold()


def _in_period(time, start, end):
    if start is not None and (time is None or time < start):
        return False
    if end is not None and (time is None or time > end):
        return False
    return True


def filter_edges(case, start=None, end=None, query=''):
    if start and end and start > end:
        raise ValueError('Время начала должно быть не позже времени окончания.')
    query = query.strip().casefold()
    labels = {node['id']: node_search_text(node) for node in case['nodes']}
    selected = []
    for edge in case['edges']:
        if not _in_period(edge_time(case, edge), start, end):
            continue
        if query and not (any(query in labels[edge[side]] for side in ('source', 'target'))
                          or query in edge_search_text(edge)):
            continue
        selected.append(edge)
    return selected


def filter_nodes(case, start=None, end=None, query=''):
    """Вершины, подходящие под фильтр сами по себе, даже если у них нет связей."""
    query = query.strip().casefold()
    found = []
    for node in case['nodes']:
        if query and query not in node_search_text(node):
            continue
        if start is not None or end is not None:
            timestamp = node.get('timestamp')
            if not _in_period(parse_time(timestamp) if timestamp else None, start, end):
                continue
        found.append(node['id'])
    return found


def build_graph(case, selected=None, extra_ids=()):
    if selected is None:
        return case['nodes'], case['edges']
    used = {edge[side] for edge in selected for side in ('source', 'target')} | set(extra_ids)
    return [node for node in case['nodes'] if node['id'] in used], selected


def edge_time(case, edge):
    if edge['timestamp'] is not None:
        return parse_time(edge['timestamp'])
    nodes = {node['id']:node for node in case['nodes']}
    for side in ('source', 'target'):
        node = nodes[edge[side]]
        if node['type']=='event' and node.get('timestamp') is not None:
            return parse_time(node['timestamp'])
    return None
