from rest_framework import serializers

from .campus_graph import get_campus_graph
from .models import Brand, Category, Color, Item, ItemImage, Location
from .tasks import remove_images_from_item, upload_images_to_cloudinary


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "category_id"]


class LocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Location
        fields = ["id", "name", "location_id"]


class ColorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Color
        fields = ["id", "name", "color_id"]


class BrandSerializer(serializers.ModelSerializer):
    class Meta:
        model = Brand
        fields = ["id", "name", "brand_id"]


class ItemImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ItemImage
        fields = ["id", "image_url", "item"]
        extra_kwargs = {"item": {"read_only": True}}


class ItemSerializer(serializers.ModelSerializer):
    images = serializers.ListField(
        child=serializers.ImageField(allow_empty_file=False),
        write_only=True,
        required=False,
    )
    remove_images = serializers.ListField(
        child=serializers.IntegerField(), write_only=True, required=False
    )
    image_urls = serializers.SerializerMethodField(read_only=True)
    image_ids = serializers.SerializerMethodField(read_only=True)
    user_id = serializers.IntegerField(source="user.id", read_only=True)
    barcode = serializers.CharField(read_only=True)
    category_name = serializers.SerializerMethodField()
    location_name = serializers.SerializerMethodField()
    color_name = serializers.SerializerMethodField()
    brand_name = serializers.SerializerMethodField()
    location = serializers.PrimaryKeyRelatedField(
        queryset=Location.objects.all(), required=False
    )

    class Meta:
        model = Item
        fields = [
            "id",
            "barcode",
            "name",
            "user_id",
            "description",
            "category",
            "category_name",
            "location",
            "location_name",
            "color",
            "color_name",
            "brand",
            "brand_name",
            "status",
            "found_lost_date",
            "created_at",
            "campus",
            "latitude",
            "longitude",
            "graph_node_id",
            "images",
            "remove_images",
            "image_urls",
            "image_ids",
        ]

    def _validate_campus_location(self, attrs, location_values):
        campus, latitude, longitude, graph_node_id, location = location_values
        has_coordinates = latitude is not None
        if campus == "gama":
            if has_coordinates or graph_node_id:
                raise serializers.ValidationError(
                    {"campus": "O Campus Gama usa apenas a lista de locais cadastrados."}
                )
            if location is None:
                raise serializers.ValidationError(
                    {"location": "Selecione um local cadastrado do Campus Gama."}
                )
            return

        if campus == "darcy" and not has_coordinates:
            raise serializers.ValidationError(
                {"latitude": "Marque a localização no mapa do Campus Darcy Ribeiro."}
            )
        if campus == "darcy" and not graph_node_id:
            raise serializers.ValidationError(
                {"graph_node_id": "Selecione um ponto do grafo do campus."}
            )
        if campus == "darcy":
            attrs["location"] = None
        if not campus and (has_coordinates or graph_node_id):
            raise serializers.ValidationError({"campus": "Selecione o campus da localização."})

        campus_graph = get_campus_graph(campus) if campus == "darcy" else None
        if campus_graph and graph_node_id not in campus_graph.nodes:
            raise serializers.ValidationError(
                {"graph_node_id": "Ponto do grafo do campus inválido."}
            )
        if (
            has_coordinates
            and campus_graph
            and not campus_graph.contains_coordinates(float(latitude), float(longitude))
        ):
            raise serializers.ValidationError(
                {"campus": "As coordenadas estão fora do campus selecionado."}
            )

    def validate(self, attrs):
        for nullable_field in ("campus", "graph_node_id"):
            if nullable_field in attrs and not attrs[nullable_field]:
                attrs[nullable_field] = None

        campus = attrs.get("campus", getattr(self.instance, "campus", None))
        latitude = attrs.get("latitude", getattr(self.instance, "latitude", None))
        longitude = attrs.get("longitude", getattr(self.instance, "longitude", None))
        graph_node_id = attrs.get(
            "graph_node_id", getattr(self.instance, "graph_node_id", None)
        )
        location = attrs.get("location", getattr(self.instance, "location", None))

        if (latitude is None) != (longitude is None):
            raise serializers.ValidationError(
                "Latitude e longitude devem ser informadas juntas."
            )
        if latitude is not None and not -90 <= latitude <= 90:
            raise serializers.ValidationError({"latitude": "Latitude inválida."})
        if longitude is not None and not -180 <= longitude <= 180:
            raise serializers.ValidationError({"longitude": "Longitude inválida."})

        self._validate_campus_location(
            attrs, (campus, latitude, longitude, graph_node_id, location)
        )

        return attrs

    def validate_images(self, value):
        for image in value:
            if not hasattr(image, "file"):
                raise serializers.ValidationError(
                    "Cada item em 'images' deve ser um arquivo válido."
                )
        return value

    def create(self, validated_data):
        images = validated_data.pop("images", [])
        MAX_IMAGES = 2

        if len(images) > MAX_IMAGES:
            raise serializers.ValidationError(
                f"Você pode adicionar no máximo {MAX_IMAGES} imagens."
            )

        item = super().create(validated_data)

        if images:
            upload_images_to_cloudinary.delay(item.id, [image.file.read() for image in images])

        return item

    def update(self, instance, validated_data):
        remove_images = validated_data.pop("remove_images", [])
        if remove_images:
            remove_images_from_item.delay(remove_images)

        images = validated_data.pop("images", [])
        MAX_IMAGES = 2

        if instance.images.count() + len(images) > MAX_IMAGES:
            raise serializers.ValidationError(
                f"Você pode adicionar no máximo {MAX_IMAGES} imagens."
            )

        if images:
            upload_images_to_cloudinary.delay(
                instance.id, [image.file.read() for image in images]
            )

        return super().update(instance, validated_data)

    def get_category_name(self, obj):
        return obj.category.name if obj.category else None

    def get_location_name(self, obj):
        return obj.location.name if obj.location else None

    def get_color_name(self, obj):
        return obj.color.name if obj.color else None

    def get_brand_name(self, obj):
        return obj.brand.name if obj.brand else None

    def get_image_urls(self, obj):
        return [image.image_url for image in obj.images.all()]

    def get_image_ids(self, obj):
        return [image.id for image in obj.images.all()]
