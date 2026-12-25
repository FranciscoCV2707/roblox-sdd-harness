"""Grafo de diálogos del diseñador. Los índices empiezan en uno como en Luau."""


def text(value, limit):
    if not isinstance(value, str) or not 1 <= len(value) <= limit or not value.isprintable() or not value.strip():
        raise ValueError(f"Usa texto de 1 a {limit} caracteres en la historia.")
    return value.strip()


def normalize(raw):
    if not isinstance(raw, list) or not 2 <= len(raw) <= 64:
        raise ValueError("story requiere una lista de 2 a 64 nodos.")
    nodes, edges, reverse = [], {}, {i: set() for i in range(1,len(raw)+1)}
    for index, node in enumerate(raw, 1):
        if not isinstance(node, dict) or set(node) != {"line","choices"}:
            raise ValueError("Cada nodo de story necesita line y choices.")
        choices = node["choices"]
        if not isinstance(choices, list) or len(choices) > 3:
            raise ValueError("Usa de cero a tres opciones por nodo.")
        clean = []
        edges[index] = set()
        for item in choices:
            if not isinstance(item, dict) or set(item) - {"mission"} != {"label", "target"}:
                raise ValueError("Cada decisión necesita label y target. mission es opcional.")
            target = item["target"]
            if type(target) is not int or not 1 <= target <= len(raw):
                raise ValueError("El destino de la decisión no existe.")
            option = dict(label=text(item["label"], 48), target=target)
            if "mission" in item:
                option["mission"] = text(item["mission"], 72)
            clean.append(option)
            edges[index].add(target)
            reverse[target].add(index)
        nodes.append(dict(line=text(node["line"], 135), choices=clean))

    def visit(graph, queue):
        seen = set()
        while queue:
            key = queue.pop()
            if key not in seen:
                seen.add(key)
                queue.extend(graph[key])
        return seen

    if visit(edges, [1]) != set(edges):
        raise ValueError("Existen nodos inaccesibles desde el primero.")
    if visit(reverse, [i for i in edges if not edges[i]]) != set(edges):
        raise ValueError("Alguna ruta de la historia quedó sin acceso a un final.")
    return nodes
