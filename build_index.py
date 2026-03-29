from rag.retriever import build_all_vector_stores

file_configs = [
    {"path": "data/tourism_attraction_locations.csv", "category": "attraction"},
    {"path": "data/tourism_hotels_locations.csv", "category": "hotel"},
    {"path": "data/tourism_restaurants_locations.csv", "category": "restaurant"},
    {"path": "data/tourism_shops_locations.csv", "category": "shop"},
]

if __name__ == "__main__":
    output_paths = build_all_vector_stores(file_configs)
    print("\n=== Build complete ===")
    for province, path in output_paths.items():
        print(f"{province} -> {path}")