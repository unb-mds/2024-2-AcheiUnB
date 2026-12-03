from .campus_graph import get_campus_graph
from .models import Item
from .tasks import send_match_notification

DEFAULT_LOCATION_HOPS = 2


def hamming_distance(barcode1: str, barcode2: str) -> int:
    """calcula a Hamming Distance entre dois barcodes"""
    return sum(c1 != c2 for c1, c2 in zip(barcode1, barcode2))


def _graph_distances(target_item: Item, max_location_hops: int):
    """Retorna as distâncias BFS quando o item foi marcado no mapa Darcy."""
    if target_item.campus != "darcy" or not target_item.graph_node_id:
        return None

    graph = get_campus_graph("darcy")
    if graph is None or target_item.graph_node_id not in graph.nodes:
        return None

    distances, _ = graph.breadth_first_search(
        target_item.graph_node_id, max_depth=max_location_hops
    )
    return distances


def _location_distance(
    target_item: Item,
    candidate: Item,
    max_location_hops: int,
    graph_distances=None,
):
    """Calcula a distância de localização sem misturar Darcy e Gama."""
    if graph_distances is None:
        graph_distances = _graph_distances(target_item, max_location_hops)
    if graph_distances is not None:
        if candidate.campus != "darcy":
            return None
        return graph_distances.get(candidate.graph_node_id)

    if target_item.campus == "gama":
        if candidate.campus != "gama" or candidate.location_id != target_item.location_id:
            return None
        return 0

    # Compatibilidade com itens antigos que ainda não têm campus/mapa.
    if (
        candidate.campus != target_item.campus
        or candidate.location_id != target_item.location_id
    ):
        return None
    return 0


def get_potential_matches(
    target_item: Item,
    opposite_status: str,
    max_distance: int,
    max_location_hops: int = DEFAULT_LOCATION_HOPS,
):
    """Obtém matches por código e localização (BFS no mapa Darcy)."""
    potential_items = Item.objects.filter(
        status=opposite_status,
        category=target_item.category,
    ).prefetch_related("images")

    graph_distances = _graph_distances(target_item, max_location_hops)
    matches = []
    for item in potential_items:
        location_distance = _location_distance(
            target_item,
            item,
            max_location_hops=max_location_hops,
            graph_distances=graph_distances,
        )
        if location_distance is None:
            continue
        barcode_distance = hamming_distance(target_item.barcode, item.barcode)
        if barcode_distance <= max_distance:
            matches.append((location_distance, barcode_distance, item))

    matches.sort(key=lambda result: (result[0], result[1], result[2].id))
    return [item for _, _, item in matches]


def generate_match_data(matches, target_item=None, max_location_hops=DEFAULT_LOCATION_HOPS):
    """Gera dados estruturados para os itens correspondentes."""
    graph_distances = (
        _graph_distances(target_item, max_location_hops) if target_item else None
    )
    data = []
    for match in matches:
        location = match.location.name if match.location else "Local não especificado"
        location_hops = None
        if match.graph_node_id and match.campus == "darcy":
            graph = get_campus_graph("darcy")
            node = graph.nodes.get(match.graph_node_id) if graph else None
            if node:
                location = node["name"]
            if graph_distances is not None:
                location_hops = graph_distances.get(match.graph_node_id)

        match_data = {
            "id": match.id,
            "name": match.name,
            "description": match.description,
            "location": location,
            "found_lost_date": (
                match.found_lost_date.strftime("%d/%m/%Y")
                if match.found_lost_date
                else "Data não especificada"
            ),
            "image_url": match.images.first().image_url if match.images.exists() else None,
        }
        if location_hops is not None:
            match_data["location_hops"] = location_hops
            if location_hops == 0:
                match_data["distance_label"] = "item no mesmo ponto do mapa"
            elif location_hops == 1:
                match_data["distance_label"] = "Item bem perto no mapa"
            else:
                match_data["distance_label"] = (
                    "Item que pode ser o seu"
                )
        data.append(match_data)
    return data


def find_and_notify_matches(
    target_item: Item,
    max_distance=2,
    max_location_hops=DEFAULT_LOCATION_HOPS,
):
    """Encontra possíveis matches para o item fornecido e notifica o usuário."""
    if target_item.status == "lost":
        matches = get_potential_matches(
            target_item,
            opposite_status="found",
            max_distance=max_distance,
            max_location_hops=max_location_hops,
        )
        if matches:
            target_item.matches.add(*matches)
            target_item.save()

            match_data = generate_match_data(
                matches, target_item=target_item, max_location_hops=max_location_hops
            )
            send_match_notification.delay(
                to_email=target_item.user.email,
                item_name=target_item.name,
                matches=match_data,
            )

    elif target_item.status == "found":
        potential_items = get_potential_matches(
            target_item,
            opposite_status="lost",
            max_distance=max_distance,
            max_location_hops=max_location_hops,
        )
        for lost_item in potential_items:
            lost_item.matches.add(target_item)
            lost_item.save()

            updated_matches = lost_item.matches.all()
            match_data = generate_match_data(
                updated_matches, target_item=lost_item, max_location_hops=max_location_hops
            )
            send_match_notification.delay(
                to_email=lost_item.user.email,
                item_name=lost_item.name,
                matches=match_data,
            )
