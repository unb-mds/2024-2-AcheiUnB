from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.test import override_settings
from rest_framework import status
from rest_framework.test import APITestCase

from users.campus_graph import CampusGraph, campus_graphs
from users.models import Item, Location


class CampusGraphAlgorithmTests(APITestCase):
    def test_every_edge_references_existing_nodes(self):
        for graph in campus_graphs.values():
            for origin, destination in graph.edges:
                assert origin in graph.nodes
                assert destination in graph.nodes

    def test_invalid_edge_identifies_the_missing_node(self):
        with pytest.raises(ValueError, match="missing"):
            CampusGraph(
                nodes={"existing": {"name": "Existing"}},
                edges=(("existing", "missing"),),
            )

    def test_every_node_is_inside_the_campus_bounds(self):
        for graph in campus_graphs.values():
            for node in graph.nodes.values():
                assert graph.contains_coordinates(node["latitude"], node["longitude"])

    def test_adjacency_lists_are_bidirectional(self):
        for graph in campus_graphs.values():
            for origin, destination in graph.edges:
                assert destination in graph.adjacency[origin]
                assert origin in graph.adjacency[destination]

    def test_bfs_returns_minimum_number_of_hops(self):
        graph = campus_graphs["darcy"]
        distances, predecessors = graph.breadth_first_search("icc_north")

        assert distances["bce"] == 1
        assert distances["rectory"] == 2
        assert predecessors["rectory"] == "bce"

    def test_bfs_respects_maximum_depth(self):
        nearby_ids = {
            node["id"]
            for node in campus_graphs["darcy"].nearby_nodes("icc_center", max_depth=1)
        }

        assert nearby_ids == {
            "icc_center",
            "icc_north",
            "icc_south",
            "bce",
            "ru",
        }

    def test_only_darcy_uses_a_connected_graph(self):
        assert set(campus_graphs) == {"darcy"}
        assert len(campus_graphs["darcy"].connected_components()) == 1

    def test_disconnected_graph_has_two_components(self):
        graph = CampusGraph(
            nodes={
                "a": {"name": "A", "latitude": 0, "longitude": 0},
                "b": {"name": "B", "latitude": 0, "longitude": 1},
                "c": {"name": "C", "latitude": 2, "longitude": 2},
            },
            edges=(("a", "b"),),
        )

        assert graph.connected_components() == [["a", "b"], ["c"]]

    def test_darcy_rejects_gama_coordinates(self):
        assert not campus_graphs["darcy"].contains_coordinates(
            -15.989600,
            -48.044650,
        )


class CampusGraphAPITests(APITestCase):
    def test_gama_text_catalog_keeps_original_locations_only(self):
        response = self.client.get("/api/locations/")

        assert response.status_code == status.HTTP_200_OK
        assert Location.objects.filter(name="UAC").exists()
        assert any(location["name"] == "UAC" for location in response.data)
        assert not Location.objects.filter(name="ICC Centro").exists()
        assert all(location["name"] != "ICC Centro" for location in response.data)

    def test_lists_darcy_graph_by_default(self):
        response = self.client.get("/api/campus-graph/")

        assert response.status_code == status.HTTP_200_OK
        assert response.data["campus"]["id"] == "darcy"
        assert len(response.data["nodes"]) == len(campus_graphs["darcy"].nodes)
        assert response.data["components_count"] == 1
        assert {campus["id"] for campus in response.data["campuses"]} == {"darcy"}

    @override_settings(CAMPUS_GRAPH_SHOW_EDGES=False)
    def test_graph_edges_are_hidden_by_default(self):
        response = self.client.get("/api/campus-graph/")

        assert response.data["edges"] == []
        assert response.data["edges_visible"] is False
        assert all(node["neighbors"] == [] for node in response.data["nodes"])

    @override_settings(CAMPUS_GRAPH_SHOW_EDGES=True)
    def test_developer_can_enable_graph_edges(self):
        response = self.client.get("/api/campus-graph/")

        assert response.data["edges"]
        assert response.data["edges_visible"] is True
        assert any(node["neighbors"] for node in response.data["nodes"])

    def test_rejects_gama_because_it_uses_the_text_catalog(self):
        response = self.client.get("/api/campus-graph/", {"campus": "gama"})

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_rejects_incomplete_coordinates(self):
        response = self.client.get("/api/campus-graph/", {"latitude": -15.76})

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_rejects_unknown_campus(self):
        response = self.client.get("/api/campus-graph/", {"campus": "planaltina"})

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    def test_rejects_coordinates_outside_selected_campus(self):
        response = self.client.get(
            "/api/campus-graph/",
            {
                "campus": "darcy",
                "latitude": -15.989600,
                "longitude": -48.044650,
            },
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST


class ItemMapLocationAPITests(APITestCase):
    def setUp(self):
        user = get_user_model().objects.create_user("map-user", password="secret")
        self.client.force_authenticate(user=user)
        self.gama_location = Location.objects.get(location_id="01")

    @patch("users.views.find_and_notify_matches_task.apply_async")
    def test_item_accepts_map_location_with_campus(self, mock_task):
        response = self.client.post(
            "/api/items/",
            {
                "name": "Chave",
                "status": "lost",
                "campus": "darcy",
                "latitude": "-15.762100",
                "longitude": "-47.870400",
                "graph_node_id": "icc_center",
            },
            format="json",
        )

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["campus"] == "darcy"
        assert response.data["graph_node_id"] == "icc_center"
        assert Item.objects.get(pk=response.data["id"]).latitude is not None

    @patch("users.views.find_and_notify_matches_task.apply_async")
    def test_gama_keeps_the_registered_location_list(self, mock_task):
        response = self.client.post(
            "/api/items/",
            {
                "name": "Chave",
                "status": "lost",
                "campus": "gama",
                "location": self.gama_location.id,
            },
            format="json",
        )

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["campus"] == "gama"
        assert response.data["location"] == self.gama_location.id
        assert response.data["latitude"] is None

    @patch("users.views.find_and_notify_matches_task.apply_async")
    def test_gama_rejects_map_coordinates(self, mock_task):
        response = self.client.post(
            "/api/items/",
            {
                "name": "Chave",
                "status": "lost",
                "campus": "gama",
                "location": self.gama_location.id,
                "latitude": "-15.989600",
                "longitude": "-48.044650",
                "graph_node_id": "uac",
            },
            format="json",
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    @patch("users.views.find_and_notify_matches_task.apply_async")
    def test_item_rejects_only_one_coordinate(self, mock_task):
        response = self.client.post(
            "/api/items/",
            {"name": "Chave", "status": "lost", "latitude": "-15.989600"},
            format="json",
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    @patch("users.views.find_and_notify_matches_task.apply_async")
    def test_item_rejects_unknown_graph_node(self, mock_task):
        response = self.client.post(
            "/api/items/",
            {
                "name": "Chave",
                "status": "lost",
                "campus": "darcy",
                "latitude": "-15.762100",
                "longitude": "-47.870400",
                "graph_node_id": "unknown",
            },
            format="json",
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    @patch("users.views.find_and_notify_matches_task.apply_async")
    def test_item_rejects_node_from_another_campus(self, mock_task):
        response = self.client.post(
            "/api/items/",
            {
                "name": "Chave",
                "status": "lost",
                "campus": "darcy",
                "latitude": "-15.762100",
                "longitude": "-47.870400",
                "graph_node_id": "uac",
            },
            format="json",
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST

    @patch("users.views.find_and_notify_matches_task.apply_async")
    def test_item_map_location_can_be_cleared_in_multipart_edit(self, mock_task):
        item = Item.objects.create(
            name="Chave",
            status="lost",
            campus="darcy",
            latitude="-15.762100",
            longitude="-47.870400",
            graph_node_id="icc_center",
        )

        response = self.client.patch(
            f"/api/items/{item.id}/",
            {"campus": "", "latitude": "", "longitude": "", "graph_node_id": ""},
            format="multipart",
        )

        assert response.status_code == status.HTTP_200_OK
        item.refresh_from_db()
        assert item.campus is None
        assert item.latitude is None
        assert item.longitude is None
        assert item.graph_node_id is None
