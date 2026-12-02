from collections import deque

COLUMNS_PER_LINE = 4
LINE_GAP = 70
ROW_WIDTH = 3200


def layout_positions(count, edges):
    adjacent = [set() for _ in range(count)]
    outgoing = [set() for _ in range(count)]
    for source, target in edges:
        adjacent[source].add(target)
        adjacent[target].add(source)
        if source != target:
            outgoing[source].add(target)
    positions = [None] * count
    remaining = set(range(count))
    offset = 0
    while remaining:
        component = set()
        pending = [min(remaining)]
        while pending:
            node = pending.pop()
            if node in component:
                continue
            component.add(node)
            pending.extend(adjacent[node] - component)
        remaining -= component
        indegree = {node: 0 for node in component}
        for node in component:
            for target in outgoing[node]:
                indegree[target] += 1
        queue = deque(sorted(node for node in component if indegree[node] == 0))
        levels = {node: 0 for node in component}
        visited = set()
        while len(visited) < len(component):
            if not queue:
                node = min(component - visited)
                levels[node] = max((levels[v] for v in visited), default=-1) + 1
                queue.append(node)
            node = queue.popleft()
            if node in visited:
                continue
            visited.add(node)
            for target in sorted(outgoing[node]):
                if target in visited:
                    continue
                levels[target] = max(levels[target], levels[node] + 1)
                indegree[target] -= 1
                if indegree[target] == 0:
                    queue.append(target)
        rows = {}
        for node in sorted(component):
            rows.setdefault(levels[node], []).append(node)
        height = max(len(row) for row in rows.values()) * 150
        for level, row in rows.items():
            start = offset + (height - (len(row) - 1) * 150) / 2
            for index, node in enumerate(row):
                positions[node] = {'x': 100 + level * 300, 'y': start + index * 150}
        offset += height + 90
    return positions


def grouped_positions(nodes, edges, groups):
    """Lay out atomic action vertices by their directed causal depth."""
    by_id = {node['id']: node for node in nodes}
    positions, boxes, columns = {}, [], []
    cursor_x = 24
    row_y = 95
    row_height = 0
    gap = 80
    assignments = [(g['id'], g['title'], [key for key in g['node_ids'] if key in by_id]) for g in groups]
    assigned = {key for _, _, members in assignments for key in members}
    remaining = [node['id'] for node in nodes if node['id'] not in assigned]
    if remaining:
        assignments.append(('__ungrouped__', 'Без группы', remaining))

    for group_id, title, members in assignments:
        if not members:
            continue
        member_set = set(members)
        outgoing = {key: set() for key in members}
        indegree = {key: 0 for key in members}
        for edge in edges:
            if (edge['source'] in member_set and edge['target'] in member_set
                    and edge.get('relation') in ('causal', 'before')
                    and edge.get('basis') != 'hypothesis'
                    and edge['target'] not in outgoing[edge['source']]):
                outgoing[edge['source']].add(edge['target'])
                indegree[edge['target']] += 1
        pending = set(members)
        ranks = {key: 0 for key in members}
        visited = set()
        while pending:
            ready = [key for key in members if key in pending and indegree[key] == 0]
            if not ready:
                # Keep malformed/cyclic input visible without inventing a cycle order.
                depth = max(ranks.values(), default=0) + 1
                for key in members:
                    if key in pending:
                        ranks[key] = depth
                break
            for key in ready:
                pending.remove(key)
                visited.add(key)
                for target in outgoing[key]:
                    if target in pending:
                        ranks[target] = max(ranks[target], ranks[key] + 1)
                        indegree[target] -= 1
        if len(members) > 1 and not any(outgoing.values()):
            # Группа без внутренних связей (например, найденные следы) идёт в ряд, а не в столбец.
            ranks = {key: index for index, key in enumerate(members)}
            outgoing = {key: set() for key in members}
        levels = {}
        for key in members:
            levels.setdefault(ranks[key], []).append(key)
        tails = {key: 0 for key in members}
        for key in sorted(members, key=lambda k: ranks[k], reverse=True):
            tails[key] = max((tails[target] + 1 for target in outgoing[key] if ranks[target] > ranks[key]), default=0)
        for keys in levels.values():
            keys.sort(key=lambda key: -tails[key])
        max_depth = max(levels, default=0)
        max_width = max(map(len, levels.values()), default=1)
        # Длинная цепочка переносится на следующую строку внутри группы,
        # чтобы граф не вытягивался в одну полосу шириной в несколько экранов.
        lines = max_depth // COLUMNS_PER_LINE + 1
        columns_used = min(max_depth + 1, COLUMNS_PER_LINE)
        line_height = max_width * 220 + LINE_GAP
        width = 150 + (columns_used - 1) * 420 + 196 + 80
        height = 220 + (max_width - 1) * 220 + (lines - 1) * line_height
        if cursor_x > 24 and cursor_x + width > ROW_WIDTH:
            cursor_x = 24
            row_y += row_height + 80
            row_height = 0
        x = cursor_x
        y = row_y
        row_height = max(row_height, height)
        boxes.append({'id': group_id, 'title': title, 'node_ids': list(members), 'x': x, 'y': y,
                      'width': width, 'height': height})
        columns.append({'title': title, 'x': x + width / 2})
        for depth, keys in levels.items():
            line, column = divmod(depth, COLUMNS_PER_LINE)
            start_y = y + 130 + line * line_height
            for slot, key in enumerate(keys):
                positions[key] = {'x': x + 150 + column * 420,
                                  'y': start_y + slot * 220}
        cursor_x += width + gap
    return [positions[node['id']] for node in nodes], boxes, columns
