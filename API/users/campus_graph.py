"""Grafo não ponderado do Campus Darcy Ribeiro.

As coordenadas servem para desenhar o grafo e associar um clique ao vértice mais
próximo; a exploração da vizinhança continua sendo feita por busca em largura
(BFS). O Campus Gama preserva o cadastro original por lista e não usa este grafo.
"""

from collections import deque
from math import asin, cos, radians, sin, sqrt

CAMPUS_CATALOG = {
    "darcy": {
        "name": "Campus Darcy Ribeiro",
        "description": "Asa Norte, Brasília",
        "center": {"latitude": -15.763100, "longitude": -47.869400},
        "bounds": {
            "south": -15.778000,
            "west": -47.881000,
            "north": -15.750000,
            "east": -47.854000,
        },
        "nodes": {
            "icc_north": {
                "name": "ICC Norte",
                "latitude": -15.761600,
                "longitude": -47.870300,
            },
            "icc_center": {
                "name": "ICC Centro",
                "latitude": -15.763200,
                "longitude": -47.870000,
            },
            "icc_south": {
                "name": "ICC Sul",
                "latitude": -15.765022,
                "longitude": -47.867819,
            },
            "bce": {
                "name": "Biblioteca Central - BCE",
                "latitude": -15.760942,
                "longitude": -47.867779,
            },
            "rectory": {
                "name": "Reitoria",
                "latitude": -15.762795,
                "longitude": -47.867028,
            },
            "ru": {
                "name": "Restaurante Universitário - RU",
                "latitude": -15.764152,
                "longitude": -47.870444,
            },
            "ft": {
                "name": "Faculdade de Tecnologia - FT",
                "latitude": -15.763450,
                "longitude": -47.872528,
            },
            "bsan": {
                "name": "Bloco de Salas de Aula Norte - BSAN",
                "latitude": -15.757126,
                "longitude": -47.871193,
            },
            "bsas": {
                "name": "Bloco de Salas de Aula Sul - BSAS",
                "latitude": -15.766889,
                "longitude": -47.866763,
            },
            "pat_pjc": {
                "name": "Pavilhões PAT/PJC",
                "latitude": -15.758793,
                "longitude": -47.870525,
            },
            "fd": {
                "name": "Faculdade de Direito - FD",
                "latitude": -15.759546,
                "longitude": -47.872105,
            },
            "iq": {
                "name": "Instituto de Química - IQ",
                "latitude": -15.768498,
                "longitude": -47.864792,
            },
            "ib": {
                "name": "Instituto de Ciências Biológicas - IB",
                "latitude": -15.766417,
                "longitude": -47.865155,
            },
            "fs": {
                "name": "Faculdade de Saúde - FS",
                "latitude": -15.768561,
                "longitude": -47.866600,
            },
            "fef": {
                "name": "Faculdade de Educação Física - FEF",
                "latitude": -15.763202,
                "longitude": -47.860494,
            },
            "co" : {
                "name": "Centro Olímpico - CO",
                "latitude": -15.763372,
                "longitude": -47.857714,
            },
            "deposito": {
                "name": "Depósito de Materiais - Depósito",
                "latitude": -15.760670,
                "longitude": -47.860516,
            },
            "beijodromo": {
                "name": "Memorial Darcy Ribeiro - Beijódromo",
                "latitude": -15.763933,
                "longitude": -47.865892,
            },
            "estacionamento_sul": {
                "name": "Estacionamento Sul - ICC Sul",
                "latitude": -15.765722,
                "longitude": -47.869334,
            },
            "estacionamento_norte": {
                "name": "Estacionamento Norte - ICC Norte",
                "latitude": -15.761085,
                "longitude": -47.872612,
            },
        },
        "edges": (
            ("bsan", "fd"),
            ("bsan", "pat_pjc"),
            ("bsas", "icc_south"),
            ("bsas", "ib"),
            ("bsas", "iq"),
            ("ft", "icc_north"),
            ("ft", "ru"),
            ("icc_north", "icc_center"),
            ("icc_north", "bce"),
            ("icc_north", "pat_pjc"),
            ("icc_center", "icc_south"),
            ("icc_center", "ru"),
            ("icc_center", "bce"),
            ("icc_south", "rectory"),
            ("bce", "rectory"),
            ("beijodromo", "rectory"),
            ("beijodromo", "icc_south"),
            ("icc_south", "ib"),
            ("bsas", "fs"),
            ("ib", "iq"),
            ("iq", "fs"),
            ("pat_pjc", "fd"),
            ("fd", "icc_north"),
            ("fef", "beijodromo"),
            ("deposito", "fef"),
            ("deposito", "co"),
            ("co", "fef"),
            ("estacionamento_norte", "icc_north"),
            ("estacionamento_norte", "ft"),
            ("estacionamento_norte", "fd"),
            ("estacionamento_sul", "icc_south"),
            ("estacionamento_sul", "bsas"),
            ("estacionamento_sul", "ru")
        ),
    },
}


class CampusGraph:
    """Grafo simples, não direcionado e representado por lista de adjacência."""

    def __init__(self, nodes, edges, campus_id=None, metadata=None):
        self.campus_id = campus_id
        self.metadata = metadata or {}
        self.nodes = nodes
        self.edges = tuple(edges)
        self.adjacency = {node_id: [] for node_id in self.nodes}

        for origin, destination in self.edges:
            missing_nodes = [
                node_id for node_id in (origin, destination) if node_id not in self.nodes
            ]
            if missing_nodes:
                missing = ", ".join(repr(node_id) for node_id in missing_nodes)
                raise ValueError(
                    f"A aresta {origin!r} -> {destination!r} referencia "
                    f"vértice(s) inexistente(s): {missing}."
                )
            self.adjacency[origin].append(destination)
            self.adjacency[destination].append(origin)

    def breadth_first_search(self, start, max_depth=None):
        """Retorna distâncias e predecessores gerados pela BFS a partir de ``start``."""
        if start not in self.nodes:
            raise KeyError(f"Vértice inexistente: {start}")

        queue = deque([start])
        distances = {start: 0}
        predecessors = {start: None}

        while queue:
            current = queue.popleft()
            if max_depth is not None and distances[current] >= max_depth:
                continue

            for neighbor in self.adjacency[current]:
                if neighbor in distances:
                    continue
                distances[neighbor] = distances[current] + 1
                predecessors[neighbor] = current
                queue.append(neighbor)

        return distances, predecessors

    def nearby_nodes(self, start, max_depth=2):
        """Lista pontos por quantidade mínima de arestas a partir da origem."""
        distances, _ = self.breadth_first_search(start, max_depth=max_depth)
        ordered_ids = sorted(distances, key=lambda node_id: (distances[node_id], node_id))
        return [
            {"id": node_id, **self.nodes[node_id], "hops": distances[node_id]}
            for node_id in ordered_ids
        ]

    def connected_components(self):
        """Encontra componentes conexos repetindo BFS nos vértices não visitados."""
        unseen = set(self.nodes)
        components = []

        while unseen:
            start = min(unseen)
            distances, _ = self.breadth_first_search(start)
            component = set(distances)
            components.append(sorted(component))
            unseen -= component

        return components

    def nearest_node(self, latitude, longitude):
        """Associa coordenadas ao vértice geograficamente mais próximo."""
        return min(
            self.nodes,
            key=lambda node_id: _haversine_distance(
                latitude,
                longitude,
                self.nodes[node_id]["latitude"],
                self.nodes[node_id]["longitude"],
            ),
        )

    def contains_coordinates(self, latitude, longitude):
        """Confere se a coordenada está no recorte configurado para o campus."""
        bounds = self.metadata.get("bounds")
        if not bounds:
            return True
        return (
            bounds["south"] <= latitude <= bounds["north"]
            and bounds["west"] <= longitude <= bounds["east"]
        )

    def serialize(self, include_edges=None):
        """Representação JSON usada pela API e pelo mapa."""
        if include_edges is None:
            from django.conf import settings

            include_edges = getattr(settings, "CAMPUS_GRAPH_SHOW_EDGES", False)
        return {
            "campus": {
                "id": self.campus_id,
                "name": self.metadata.get("name"),
                "description": self.metadata.get("description"),
            },
            "center": self.metadata.get("center"),
            "bounds": self.metadata.get("bounds"),
            "nodes": [
                {
                    "id": node_id,
                    **node,
                    "neighbors": self.adjacency[node_id] if include_edges else [],
                }
                for node_id, node in self.nodes.items()
            ],
            "edges": [list(edge) for edge in self.edges] if include_edges else [],
            "edges_visible": bool(include_edges),
            "components_count": len(self.connected_components()),
        }


def _haversine_distance(lat_a, lon_a, lat_b, lon_b):
    """Distância aproximada sobre a Terra, em metros."""
    earth_radius = 6_371_000
    lat_a, lon_a, lat_b, lon_b = map(radians, (lat_a, lon_a, lat_b, lon_b))
    delta_latitude = lat_b - lat_a
    delta_longitude = lon_b - lon_a
    haversine = sin(delta_latitude / 2) ** 2 + (
        cos(lat_a) * cos(lat_b) * sin(delta_longitude / 2) ** 2
    )
    return 2 * earth_radius * asin(sqrt(haversine))


campus_graphs = {
    campus_id: CampusGraph(
        nodes=config["nodes"],
        edges=config["edges"],
        campus_id=campus_id,
        metadata={
            key: value for key, value in config.items() if key not in {"nodes", "edges"}
        },
    )
    for campus_id, config in CAMPUS_CATALOG.items()
}


def get_campus_graph(campus_id):
    """Obtém o grafo do campus ou ``None`` quando a opção não existe."""
    return campus_graphs.get(campus_id)


def serialize_campus_options():
    """Lista mínima para montar o seletor de campus no frontend."""
    return [
        {
            "id": campus_id,
            "name": graph.metadata["name"],
            "description": graph.metadata["description"],
        }
        for campus_id, graph in campus_graphs.items()
    ]


def parse_graph_query(query_params, campus_graph):
    """Valida as coordenadas opcionais recebidas pelo endpoint do grafo."""
    latitude = query_params.get("latitude")
    longitude = query_params.get("longitude")

    if latitude is None and longitude is None:
        return None
    if latitude is None or longitude is None:
        raise ValueError("Latitude e longitude devem ser informadas juntas.")

    try:
        latitude = float(latitude)
        longitude = float(longitude)
        max_depth = int(query_params.get("max_depth", 2))
    except (TypeError, ValueError) as error:
        raise ValueError("Coordenadas ou profundidade inválidas.") from error

    if not -90 <= latitude <= 90 or not -180 <= longitude <= 180 or not 0 <= max_depth <= 4:
        raise ValueError("Coordenadas ou profundidade fora do intervalo aceito.")
    if not campus_graph.contains_coordinates(latitude, longitude):
        raise ValueError("As coordenadas estão fora do campus selecionado.")

    return latitude, longitude, max_depth


# Compatibilidade com imports anteriores; Darcy é o campus padrão da interface.
campus_graph = campus_graphs["darcy"]
