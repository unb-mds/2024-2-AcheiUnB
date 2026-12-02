export default class Item {
  constructor(
    user = null,
    name = "",
    category = "",
    location = "",
    campus = null,
    latitude = null,
    longitude = null,
    graph_node_id = null,
    color = "",
    found_lost_date = "",
    brand = "",
    description = null,
    images = null,
    status = "",
    barcode = "",
    requiredFields = ["name", "category", "campus"],
  ) {
    this.user = user;
    this.name = name;
    this.category = category;
    this.location = location;
    this.campus = campus;
    this.latitude = latitude;
    this.longitude = longitude;
    this.graph_node_id = graph_node_id;
    this.color = color;
    this.brand = brand;
    this.description = description;
    this.images = images;
    this.status = status;
    this.found_lost_date = found_lost_date;
    this.barcode = barcode;
    this.requiredFields = requiredFields;
  }
}
