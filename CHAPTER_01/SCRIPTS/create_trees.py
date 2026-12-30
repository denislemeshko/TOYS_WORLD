import math
import random

import bmesh
import bpy
from mathutils import Vector


COLLECTION_NAME = "TOYS_WORLD_Trees"
LANDSCAPE_OBJECT_NAME = "TOYS_WORLD_Landscape_Surface"
SAND_PLATFORM_NAME = "TOYS_WORLD_Ground.004"
SHRUB_COLLECTION_NAME = "TOYS_WORLD_Shrubs"
SHRUB_OBJECT_PREFIX = "TOYS_WORLD_Shrub_"
PATH_PREFIX = "TOYS_WORLD_Path_"

TREE_COUNT = 4
SHRUB_COUNT = 8
MIN_TREE_HEIGHT = 3.0
MAX_TREE_HEIGHT = 4.0
MIN_CANOPY_RADIUS = 0.85
MAX_CANOPY_RADIUS = 1.10
TREE_CLEARANCE = 0.20
PLACEMENT_STEP = 0.10
CANOPY_LOBE_MIN = 6
CANOPY_LOBE_MAX = 8
ICOSPHERE_SUBDIVISIONS = 3
TRUNK_RING_COUNT = 8
TRUNK_SIDE_COUNT = 8
RANDOM_SEED = 20261230

TRUNK_COLOR = (0.25, 0.15, 0.09, 1.0)
GREEN_COLORS = (
    (0.14, 0.30, 0.11, 1.0),
    (0.25, 0.43, 0.16, 1.0),
    (0.39, 0.55, 0.23, 1.0),
)


def get_world_bounds(obj):
    world_corners = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    return {
        "min_x": min(point.x for point in world_corners),
        "max_x": max(point.x for point in world_corners),
        "min_y": min(point.y for point in world_corners),
        "max_y": max(point.y for point in world_corners),
        "max_z": max(point.z for point in world_corners),
    }


def get_unique_path_bounds(paths):
    unique_bounds = []
    seen_bounds = set()
    bound_keys = ("min_x", "max_x", "min_y", "max_y")

    for path in paths:
        bounds = get_world_bounds(path)
        key = tuple(round(bounds[key], 4) for key in bound_keys)
        if key not in seen_bounds:
            seen_bounds.add(key)
            unique_bounds.append(bounds)

    return unique_bounds


def circle_intersects_bounds(x, y, radius, bounds):
    nearest_x = max(bounds["min_x"] - x, 0.0, x - bounds["max_x"])
    nearest_y = max(bounds["min_y"] - y, 0.0, y - bounds["max_y"])
    padded_radius = radius + TREE_CLEARANCE
    return nearest_x * nearest_x + nearest_y * nearest_y < padded_radius**2


def trees_are_separated(x, y, radius, placements):
    for other_x, other_y, other_radius in placements:
        min_distance = radius + other_radius + TREE_CLEARANCE
        if (x - other_x) ** 2 + (y - other_y) ** 2 < min_distance**2:
            return False
    return True


def get_shrub_groups(shrub_objects, sand_bounds):
    groups = {
        "north": [],
        "south": [],
        "east": [],
        "west": [],
    }

    for shrub in shrub_objects:
        bounds = get_world_bounds(shrub)
        center_x = (bounds["min_x"] + bounds["max_x"]) * 0.5
        center_y = (bounds["min_y"] + bounds["max_y"]) * 0.5
        if center_y > sand_bounds["max_y"]:
            side = "north"
        elif center_y < sand_bounds["min_y"]:
            side = "south"
        elif center_x > sand_bounds["max_x"]:
            side = "east"
        elif center_x < sand_bounds["min_x"]:
            side = "west"
        else:
            raise RuntimeError(
                f"Куст '{shrub.name}' не находится снаружи площадки."
            )
        groups[side].append((bounds, center_x, center_y))

    for side, shrubs in groups.items():
        if len(shrubs) != 2:
            raise RuntimeError(
                f"Ожидалось ровно 2 куста с внешней стороны '{side}', "
                f"найдено: {len(shrubs)}."
            )

    return groups


def make_tree_placements(
    shrub_groups,
    path_bounds,
    sand_bounds,
    surface_bounds,
    tree_specs,
):
    exclusions = [sand_bounds] + path_bounds
    shrub_bounds = [
        bounds
        for shrubs in shrub_groups.values()
        for bounds, _, _ in shrubs
    ]
    exclusions.extend(shrub_bounds)
    placements = []
    placement_sides = (
        ("north", 1.0),
        ("south", -1.0),
        ("east", 1.0),
        ("west", -1.0),
    )
    x_span = surface_bounds["max_x"] - surface_bounds["min_x"]
    y_span = surface_bounds["max_y"] - surface_bounds["min_y"]
    max_search_steps = int(
        math.ceil(max(x_span, y_span) / PLACEMENT_STEP)
    )

    for index, (side, direction) in enumerate(placement_sides):
        bounds_and_centers = shrub_groups[side]
        tree_radius = tree_specs[index]["canopy_radius"]
        if side in ("north", "south"):
            x = sum(center_x for _, center_x, _ in bounds_and_centers) / 2
            if side == "north":
                edge_y = max(bounds["max_y"] for bounds, _, _ in bounds_and_centers)
            else:
                edge_y = min(bounds["min_y"] for bounds, _, _ in bounds_and_centers)
            y = edge_y + direction * (tree_radius + TREE_CLEARANCE)
            move_x, move_y = 0.0, direction * PLACEMENT_STEP
        else:
            y = sum(center_y for _, _, center_y in bounds_and_centers) / 2
            if side == "east":
                edge_x = max(bounds["max_x"] for bounds, _, _ in bounds_and_centers)
            else:
                edge_x = min(bounds["min_x"] for bounds, _, _ in bounds_and_centers)
            x = edge_x + direction * (tree_radius + TREE_CLEARANCE)
            move_x, move_y = direction * PLACEMENT_STEP, 0.0

        for _ in range(max_search_steps):
            inside_surface = (
                x - tree_radius >= surface_bounds["min_x"]
                and x + tree_radius <= surface_bounds["max_x"]
                and y - tree_radius >= surface_bounds["min_y"]
                and y + tree_radius <= surface_bounds["max_y"]
            )
            clear_of_scene = not any(
                circle_intersects_bounds(x, y, tree_radius, bounds)
                for bounds in exclusions
            )
            clear_of_trees = trees_are_separated(
                x,
                y,
                tree_radius,
                placements,
            )
            if inside_surface and clear_of_scene and clear_of_trees:
                placements.append((x, y, tree_radius))
                break

            x += move_x
            y += move_y
        else:
            raise RuntimeError(
                f"Не удалось найти свободное место для дерева "
                f"с внешней стороны '{side}'."
            )

    if len(placements) != TREE_COUNT:
        raise RuntimeError("Не удалось подготовить ровно 4 места для деревьев.")

    return placements


def create_material(name, color, roughness):
    material = bpy.data.materials.new(name=name)
    material.diffuse_color = color
    material.use_nodes = True

    shader = material.node_tree.nodes.get("Principled BSDF")
    if shader is None:
        raise RuntimeError(
            f"Не удалось создать шейдер материала '{material.name}'."
        )

    shader.inputs["Base Color"].default_value = color
    shader.inputs["Roughness"].default_value = roughness
    return material


def create_tree_materials():
    trunk_material = create_material(
        "TOYS WORLD - Tree Bark",
        TRUNK_COLOR,
        0.9,
    )
    foliage_materials = [
        create_material(
            f"TOYS WORLD - Tree Green {index}",
            color,
            0.86,
        )
        for index, color in enumerate(GREEN_COLORS, start=1)
    ]
    return [trunk_material] + foliage_materials


def add_curved_trunk(
    bm,
    trunk_height,
    trunk_radius,
    bend_x,
    bend_y,
):
    rings = []
    for ring_index in range(TRUNK_RING_COUNT + 1):
        t = ring_index / TRUNK_RING_COUNT
        radius = trunk_radius * (1.0 - 0.52 * t)
        center_x = bend_x * (0.30 * t + math.sin(math.pi * t))
        center_y = bend_y * (0.30 * t + math.sin(math.pi * t))
        ring = []

        for side_index in range(TRUNK_SIDE_COUNT):
            angle = math.tau * side_index / TRUNK_SIDE_COUNT
            ring.append(
                bm.verts.new(
                    (
                        center_x + math.cos(angle) * radius,
                        center_y + math.sin(angle) * radius,
                        t * trunk_height,
                    )
                )
            )
        rings.append(ring)

    for ring_index in range(TRUNK_RING_COUNT):
        for side_index in range(TRUNK_SIDE_COUNT):
            next_side = (side_index + 1) % TRUNK_SIDE_COUNT
            face = bm.faces.new(
                (
                    rings[ring_index][side_index],
                    rings[ring_index][next_side],
                    rings[ring_index + 1][next_side],
                    rings[ring_index + 1][side_index],
                )
            )
            face.material_index = 0
            face.smooth = True

    bottom_cap = bm.faces.new(tuple(reversed(rings[0])))
    bottom_cap.material_index = 0
    top_cap = bm.faces.new(tuple(rings[-1]))
    top_cap.material_index = 0


def create_tree_mesh(
    name,
    height,
    canopy_radius,
    trunk_height,
    trunk_radius,
    materials,
    rng,
):
    bm = bmesh.new()
    bend_x = rng.uniform(-0.09, 0.09)
    bend_y = rng.uniform(-0.09, 0.09)
    add_curved_trunk(
        bm,
        trunk_height,
        trunk_radius,
        bend_x,
        bend_y,
    )

    canopy_base_z = trunk_height * 0.88
    canopy_height = height - canopy_base_z
    lobe_count = rng.randint(CANOPY_LOBE_MIN, CANOPY_LOBE_MAX)
    lobe_specs = [
        (
            0.0,
            0.0,
            canopy_base_z + 0.42 * canopy_height,
            0.56 * canopy_radius,
            0.52 * canopy_radius,
            0.44 * canopy_height,
        ),
        (
            rng.uniform(-0.06, 0.06) * canopy_radius,
            rng.uniform(-0.06, 0.06) * canopy_radius,
            canopy_base_z + 0.78 * canopy_height,
            0.40 * canopy_radius,
            0.36 * canopy_radius,
            0.22 * canopy_height,
        ),
        (
            rng.uniform(-0.05, 0.05) * canopy_radius,
            rng.uniform(-0.05, 0.05) * canopy_radius,
            canopy_base_z + 0.17 * canopy_height,
            0.36 * canopy_radius,
            0.34 * canopy_radius,
            0.17 * canopy_height,
        ),
    ]

    satellite_count = lobe_count - len(lobe_specs)
    start_angle = rng.uniform(0.0, math.tau)
    for index in range(satellite_count):
        angle = (
            start_angle
            + math.tau * index / satellite_count
            + rng.uniform(-0.32, 0.32)
        )
        center_distance = rng.uniform(0.42, 0.56) * canopy_radius
        lobe_radius = (
            canopy_radius
            - center_distance
            - rng.uniform(0.0, 0.04) * canopy_radius
        )
        center_z = canopy_base_z + rng.uniform(
            0.24,
            0.66,
        ) * canopy_height
        half_height = min(
            rng.uniform(0.18, 0.29) * canopy_height,
            center_z - canopy_base_z,
            height - center_z,
        )
        lobe_specs.append(
            (
                math.cos(angle) * center_distance,
                math.sin(angle) * center_distance,
                center_z,
                lobe_radius * rng.uniform(0.86, 1.0),
                lobe_radius * rng.uniform(0.86, 1.0),
                half_height,
            )
        )

    min_z = 0.0
    max_z = trunk_height
    for center_x, center_y, center_z, radius_x, radius_y, half_height in lobe_specs:
        result = bmesh.ops.create_icosphere(
            bm,
            subdivisions=ICOSPHERE_SUBDIVISIONS,
            radius=1.0,
        )
        lobe_x = rng.uniform(-1.0, 1.0)
        lobe_y = rng.uniform(-1.0, 1.0)
        for vertex in result["verts"]:
            source = vertex.co.copy()
            bulge = max(0.0, source.x * lobe_x + source.y * lobe_y)
            distortion = rng.uniform(0.93, 1.0) * (1.0 - 0.05 * bulge)
            vertex.co = (
                center_x + source.x * radius_x * distortion,
                center_y + source.y * radius_y * distortion,
                center_z + source.z * half_height,
            )
            min_z = min(min_z, vertex.co.z)
            max_z = max(max_z, vertex.co.z)

        for face in {f for v in result["verts"] for f in v.link_faces}:
            face.material_index = 1
            face.smooth = True

    z_scale = height / (max_z - min_z)
    for vertex in bm.verts:
        vertex.co.z = (vertex.co.z - min_z) * z_scale

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    for material in materials:
        mesh.materials.append(material)

    mapped_canopy_base = (canopy_base_z - min_z) * z_scale
    mapped_canopy_height = height - mapped_canopy_base
    for polygon in mesh.polygons:
        if polygon.material_index == 0:
            continue

        canopy_progress = (
            polygon.center.z - mapped_canopy_base
        ) / mapped_canopy_height
        if canopy_progress < 0.30:
            polygon.material_index = 1
        elif canopy_progress > 0.68 and rng.random() < 0.72:
            polygon.material_index = 3
        else:
            polygon.material_index = 2
        polygon.use_smooth = True

    return mesh


def create_trees():
    if bpy.data.collections.get(COLLECTION_NAME) is not None:
        raise RuntimeError(
            f"Коллекция '{COLLECTION_NAME}' уже существует. "
            "Повторное создание деревьев отменено."
        )

    existing_trees = [
        bpy.data.objects.get(f"TOYS_WORLD_Tree_{index:02d}")
        for index in range(1, TREE_COUNT + 1)
    ]
    if any(existing_trees):
        raise RuntimeError(
            "В сцене уже есть объекты TOYS_WORLD_Tree_XX. "
            "Повторное создание отменено."
        )

    scene = bpy.context.scene
    landscape = scene.objects.get(LANDSCAPE_OBJECT_NAME)
    if landscape is None or landscape.type != "MESH":
        raise RuntimeError(
            f"Не найдена поверхность ландшафта '{LANDSCAPE_OBJECT_NAME}'."
        )

    sand_platform = scene.objects.get(SAND_PLATFORM_NAME)
    if sand_platform is None:
        raise RuntimeError(
            f"Не найдена песочная площадка '{SAND_PLATFORM_NAME}'."
        )

    shrub_collection = bpy.data.collections.get(SHRUB_COLLECTION_NAME)
    if shrub_collection is None:
        raise RuntimeError(
            f"Не найдена коллекция кустарников '{SHRUB_COLLECTION_NAME}'. "
            "Сначала создайте кустарники."
        )
    shrub_objects = [
        obj
        for obj in shrub_collection.objects
        if obj.type == "MESH" and obj.name.startswith(SHRUB_OBJECT_PREFIX)
    ]
    if len(shrub_objects) != SHRUB_COUNT:
        raise RuntimeError(
            f"Ожидалось {SHRUB_COUNT} кустов в '{SHRUB_COLLECTION_NAME}', "
            f"найдено: {len(shrub_objects)}."
        )

    paths = [
        obj
        for obj in scene.objects
        if obj.type == "MESH" and obj.name.startswith(PATH_PREFIX)
    ]
    if not paths:
        raise RuntimeError(
            f"Не найдены дорожки с именами, начинающимися на '{PATH_PREFIX}'."
        )

    sand_bounds = get_world_bounds(sand_platform)
    surface_bounds = get_world_bounds(landscape)
    path_bounds = get_unique_path_bounds(paths)
    shrub_groups = get_shrub_groups(shrub_objects, sand_bounds)

    rng = random.Random(RANDOM_SEED)
    tree_specs = []
    for _ in range(TREE_COUNT):
        height = rng.uniform(MIN_TREE_HEIGHT, MAX_TREE_HEIGHT)
        tree_specs.append(
            {
                "height": height,
                "canopy_radius": rng.uniform(
                    MIN_CANOPY_RADIUS,
                    MAX_CANOPY_RADIUS,
                ),
                "trunk_height": height * rng.uniform(0.54, 0.62),
                "trunk_radius": rng.uniform(0.13, 0.18),
            }
        )

    placements = make_tree_placements(
        shrub_groups,
        path_bounds,
        sand_bounds,
        surface_bounds,
        tree_specs,
    )

    materials = create_tree_materials()
    collection = bpy.data.collections.new(COLLECTION_NAME)
    scene.collection.children.link(collection)
    base_z = surface_bounds["max_z"] + 0.005

    for index, (spec, placement) in enumerate(
        zip(tree_specs, placements),
        start=1,
    ):
        x, y, _ = placement
        mesh = create_tree_mesh(
            f"TOYS_WORLD_Tree_{index:02d}_Mesh",
            spec["height"],
            spec["canopy_radius"],
            spec["trunk_height"],
            spec["trunk_radius"],
            materials,
            rng,
        )
        tree = bpy.data.objects.new(f"TOYS_WORLD_Tree_{index:02d}", mesh)
        tree.location = (x, y, base_z)
        collection.objects.link(tree)

    print(
        f"TOYS WORLD: создано {TREE_COUNT} деревьев высотой "
        f"{MIN_TREE_HEIGHT:.1f}–{MAX_TREE_HEIGHT:.1f} м; "
        f"учтены кустарники, площадка и {len(path_bounds)} уникальных "
        "границ дорожек."
    )


create_trees()