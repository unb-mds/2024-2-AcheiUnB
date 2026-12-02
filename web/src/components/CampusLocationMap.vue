<template>
  <section
    class="w-full"
    :aria-label="readOnly ? 'Local do item no mapa' : 'Selecionar local no mapa'"
  >
    <div v-if="!readOnly" class="mb-3 flex flex-col gap-3">
      <div class="flex flex-col gap-1">
        <div class="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <label class="font-inter block text-sm font-bold text-azul">
            Ponto no mapa <span class="text-red-500">*</span>
          </label>
          <button
            type="button"
            class="rounded-full border border-azul px-3 py-1 text-sm font-semibold text-azul hover:bg-blue-50 disabled:opacity-50"
            :disabled="locating || mapLoading"
            @click="useCurrentLocation"
          >
            {{ locating ? "Localizando..." : "Usar minha localização" }}
          </button>
        </div>
        <p class="text-xs text-gray-600">
          Clique dentro do Campus Darcy Ribeiro ou em um ponto sugerido. Os locais próximos são
          percorridos por BFS no grafo do campus.
        </p>
      </div>
    </div>

    <p v-else class="mb-2 text-sm font-semibold text-azul">
      {{ activeCampusName }}
    </p>

    <div
      ref="mapElement"
      class="campus-map w-full overflow-hidden rounded-lg border border-gray-300"
      :class="readOnly ? 'h-64' : 'h-80'"
      role="application"
      :aria-label="
        readOnly
          ? `Mapa com a localização cadastrada no ${activeCampusName}`
          : `Mapa interativo do ${activeCampusName}`
      "
    ></div>

    <div v-if="mapError" class="mt-2 rounded-md bg-red-50 p-3 text-sm text-red-700" role="alert">
      {{ mapError }}
    </div>

    <div v-if="hasCoordinates" class="mt-2 flex flex-wrap items-center gap-2 text-sm text-gray-700">
      <span class="font-semibold">Ponto marcado:</span>
      <span>{{ formattedCoordinates }}</span>
      <a
        :href="openStreetMapUrl"
        target="_blank"
        rel="noopener noreferrer"
        class="text-azul underline"
      >
        Abrir no OpenStreetMap
      </a>
      <button v-if="!readOnly" type="button" class="text-red-600 underline" @click="clearLocation">
        Limpar
      </button>
    </div>

    <div v-if="!readOnly && nearbyNodes.length" class="mt-3">
      <p class="mb-2 text-sm font-semibold text-azul">Pontos próximos por número de ligações</p>
      <div class="flex flex-wrap gap-2">
        <button
          v-for="node in nearbyNodes"
          :key="node.id"
          type="button"
          class="rounded-full border px-3 py-1 text-xs transition"
          :class="
            node.id === modelValue?.graph_node_id
              ? 'border-azul bg-azul text-white'
              : 'border-azul bg-white text-azul hover:bg-blue-50'
          "
          @click="selectGraphNode(node)"
        >
          {{ node.name }} · {{ node.hops }} {{ node.hops === 1 ? "ligação" : "ligações" }}
        </button>
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import L from "leaflet";
import { maplibreGL } from "@maplibre/maplibre-gl-leaflet";
import { setWorkerUrl } from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import "leaflet/dist/leaflet.css";
import "maplibre-gl/dist/maplibre-gl.css";

import api from "../services/api";

const DEFAULT_CAMPUS = "darcy";
const MAP_STYLE_URL =
  import.meta.env.VITE_MAP_STYLE_URL || "https://tiles.openfreemap.org/styles/liberty";

setWorkerUrl(workerUrl);

const props = defineProps({
  modelValue: {
    type: Object,
    default: () => ({ campus: null, latitude: null, longitude: null, graph_node_id: null }),
  },
  readOnly: {
    type: Boolean,
    default: false,
  },
});

const emit = defineEmits(["update:modelValue"]);
const mapElement = ref(null);
const mapError = ref("");
const mapLoading = ref(false);
const locating = ref(false);
const nearbyNodes = ref([]);
const graphData = ref({ nodes: [], edges: [] });
const selectedCampus = ref(DEFAULT_CAMPUS);

let map;
let graphLayer;
let selectedMarker;
let resizeObserver;

const hasCoordinates = computed(
  () => props.modelValue?.latitude != null && props.modelValue?.longitude != null,
);

const activeCampusName = computed(() => "Campus Darcy Ribeiro");

const formattedCoordinates = computed(() => {
  if (!hasCoordinates.value) return "";
  return `${Number(props.modelValue.latitude).toFixed(6)}, ${Number(props.modelValue.longitude).toFixed(6)}`;
});

const openStreetMapUrl = computed(() => {
  if (!hasCoordinates.value) return "https://www.openstreetmap.org";
  const latitude = Number(props.modelValue.latitude);
  const longitude = Number(props.modelValue.longitude);
  return `https://www.openstreetmap.org/?mlat=${latitude}&mlon=${longitude}#map=18/${latitude}/${longitude}`;
});

function selectedPointIcon() {
  return L.divIcon({
    className: "selected-point-icon",
    html: '<span aria-hidden="true"></span>',
    iconSize: [24, 24],
    iconAnchor: [12, 12],
  });
}

function campusBounds() {
  const bounds = graphData.value.bounds;
  if (!bounds) return null;
  return [
    [bounds.south, bounds.west],
    [bounds.north, bounds.east],
  ];
}

function drawGraph() {
  if (!map) return;
  graphLayer?.clearLayers();
  const nodesById = Object.fromEntries(graphData.value.nodes.map((node) => [node.id, node]));

  graphData.value.edges.forEach(([originId, destinationId]) => {
    const origin = nodesById[originId];
    const destination = nodesById[destinationId];
    if (!origin || !destination) return;
    L.polyline(
      [
        [origin.latitude, origin.longitude],
        [destination.latitude, destination.longitude],
      ],
      { color: "#174a7e", weight: 3, opacity: 0.55, dashArray: "6 5" },
    ).addTo(graphLayer);
  });

  graphData.value.nodes.forEach((node) => {
    const point = L.circleMarker([node.latitude, node.longitude], {
      radius: 6,
      color: "#174a7e",
      fillColor: "#f58220",
      fillOpacity: 0.95,
      weight: 2,
      bubblingMouseEvents: false,
    }).bindTooltip(node.name);
    point.addTo(graphLayer);
    if (!props.readOnly) point.on("click", () => selectGraphNode({ ...node, hops: 0 }));
  });
}

function updateSelectedMarker() {
  if (!map) return;
  if (selectedMarker) {
    selectedMarker.remove();
    selectedMarker = null;
  }
  if (!hasCoordinates.value) return;

  const coordinates = [Number(props.modelValue.latitude), Number(props.modelValue.longitude)];
  selectedMarker = L.marker(coordinates, { icon: selectedPointIcon() })
    .bindTooltip("Local informado", { permanent: props.readOnly, direction: "top" })
    .addTo(map);
  map.panTo(coordinates);
}

async function loadCampus(recenter = true) {
  mapLoading.value = true;
  mapError.value = "";
  try {
    const response = await api.get("/campus-graph/", { params: { campus: DEFAULT_CAMPUS } });
    graphData.value = response.data;

    if (map) {
      drawGraph();
      const bounds = campusBounds();
      if (bounds) map.setMaxBounds(bounds);
      if (recenter) {
        map.setView([response.data.center.latitude, response.data.center.longitude], 16);
      }
    }
  } catch (error) {
    mapError.value = "Não foi possível carregar o mapa do campus.";
  } finally {
    mapLoading.value = false;
  }
}

async function selectCoordinate(latitude, longitude) {
  mapError.value = "";
  try {
    const response = await api.get("/campus-graph/", {
      params: { campus: selectedCampus.value, latitude, longitude, max_depth: 2 },
    });
    nearbyNodes.value = response.data.nearby_nodes;
    emit("update:modelValue", {
      campus: selectedCampus.value,
      latitude: Number(latitude).toFixed(6),
      longitude: Number(longitude).toFixed(6),
      graph_node_id: response.data.nearest_node,
    });
  } catch (error) {
    mapError.value = `Escolha um ponto dentro do ${activeCampusName.value}.`;
  }
}

function selectGraphNode(node) {
  selectCoordinate(node.latitude, node.longitude);
}

function clearLocation() {
  nearbyNodes.value = [];
  emit("update:modelValue", {
    campus: DEFAULT_CAMPUS,
    latitude: null,
    longitude: null,
    graph_node_id: null,
  });
}

function useCurrentLocation() {
  if (!navigator.geolocation) {
    mapError.value = "Seu navegador não oferece geolocalização.";
    return;
  }

  locating.value = true;
  navigator.geolocation.getCurrentPosition(
    ({ coords }) => {
      locating.value = false;
      selectCoordinate(coords.latitude, coords.longitude);
    },
    () => {
      locating.value = false;
      mapError.value = "Não foi possível acessar sua localização. Você ainda pode clicar no mapa.";
    },
    { enableHighAccuracy: true, timeout: 10000 },
  );
}

async function initializeMap() {
  await loadCampus(false);
  if (!graphData.value.center) return;

  map = L.map(mapElement.value, {
    center: [graphData.value.center.latitude, graphData.value.center.longitude],
    zoom: 16,
    scrollWheelZoom: false,
    zoomControl: true,
    maxBounds: campusBounds(),
    maxBoundsViscosity: 1,
  });
  graphLayer = L.layerGroup().addTo(map);

  maplibreGL({ style: MAP_STYLE_URL }).addTo(map);
  map.attributionControl.addAttribution(
    '<a href="https://openfreemap.org">OpenFreeMap</a> | &copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>',
  );

  drawGraph();
  updateSelectedMarker();
  if (!props.readOnly) {
    map.on("click", ({ latlng }) => selectCoordinate(latlng.lat, latlng.lng));
  }

  resizeObserver = new ResizeObserver(() => map?.invalidateSize());
  resizeObserver.observe(mapElement.value);
  await nextTick();
  map.invalidateSize();
}

watch(
  () => [props.modelValue?.latitude, props.modelValue?.longitude],
  () => updateSelectedMarker(),
);

onMounted(initializeMap);

onBeforeUnmount(() => {
  resizeObserver?.disconnect();
  map?.remove();
});
</script>

<style scoped>
.campus-map {
  z-index: 0;
}

:deep(.selected-point-icon span) {
  display: block;
  width: 24px;
  height: 24px;
  border: 4px solid white;
  border-radius: 9999px;
  background: #f58220;
  box-shadow: 0 1px 8px rgb(0 0 0 / 45%);
}
</style>
