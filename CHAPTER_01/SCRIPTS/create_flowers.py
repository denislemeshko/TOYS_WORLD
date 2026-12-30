import math
import random

import bmesh
import bpy
from mathutils import Vector


COLLECTION_NAME = "TOYS_WORLD_Flowers"
LANDSCAPE_OBJECT_NAME = "TOYS_WORLD_Landscape_Surface"
SAND_PLATFORM_NAME = "TOYS_WORLD_Ground.004"
SHRUB_COLLECTION_NAME = "TOYS_WORLD_Shrubs"
TREE_COLLECTION_NAME = "TOYS_WORLD_Trees"
SHRUB_OBJECT_PREFIX = "TOYS_WORLD_Shrub_"
TREE_OBJECT_PREFIX = "TOYS_WORLD_Tree_"
PATH_PREFIX = "TOYS_WORLD_Path_"

FLOWER_GROUP_COUNT = 12
FLOWERS_PER_GROUP_MIN = 5
FLOWERS_PER_GROUP_MAX = 7
EXPECTED_SHRUB_COUNT = 8
EXPECTED_TREE_COUNT = 4
MIN_FLOWER_HEIGHT = 0.3
MAX_FLOWER_HEIGHT = 0.4

GROUP_FOOTPRINT_RADIUS = 0.36
FLOWER_CLEARANCE = 0.18
PLACEMENT_STEP = 0.10
MAX_GROUP_SHIFT = 1.5
STEM_RING_COUNT = 4
STEM_SIDE_COUNT = 6
LEAF_SPHERE_SUBDIVISIONS = 2
PETAL_SPHERE_SUBDIVISIONS = 2
CENTER_SPHERE_SUBDIVISIONS = 2
RANDOM_SEED = 20261230

STEM_COLOR = (0.19, 0.37, 0.16, 1.0)
PETAL_COLORS = (
    (0.97, 0.94, 0.85, 1.0),
    (0.94, 0.62, 0.69, 1.0),
    (0.96, 0.73, 0.30, 1.0),
)
CENTER_COLOR = (0.84, 0.46, 0.14, 1.0)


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
    padded_radius = radius + FLOWER_CLEARANCE
    return nearest_x * nearest_x + nearest_y * nearest_y < padded_radius**2


def groups_are_separated(x, y, radius, placements):
    for other_x, other_y in placements:
        min_distance = radius * 2 + FLOWER_CLEARANCE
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


def make_flower_group_placements(
    shrub_groups,
    path_bounds,
    tree_bounds,
    sand_bounds,
    surface_bounds,
):
    shrub_bounds = [
        bounds
        for shrubs in shrub_groups.values()
        for bounds, _, _ in shrubs
    ]
    exclusions = [sand_bounds] + path_bounds + shrub_bounds + tree_bounds
    placements = []
    sides = (
        "north",
        "south",
        "east",
        "west",
    )
    search_radius = 3.0
    max_shift_steps = int(search_radius / PLACEMENT_STEP)
    search_offsets = [
        (step_x * PLACEMENT_STEP, step_y * PLACEMENT_STEP)
        for step_x in range(-max_shift_steps, max_shift_steps + 1)
        for step_y in range(-max_shift_steps, max_shift_steps + 1)
        if (step_x * PLACEMENT_STEP) ** 2
        + (step_y * PLACEMENT_STEP) ** 2
        <= search_radius**2
    ]
    search_offsets.sort(key=lambda offset: offset[0] ** 2 + offset[1] ** 2)

    for side in sides:
        shrubs = shrub_groups[side]
        centers_x = [center_x for _, center_x, _ in shrubs]
        centers_y = [center_y for _, _, center_y in shrubs]
        if side in ("north", "south"):
            center_y = sum(centers_y) / len(centers_y)
            low_x = min(bounds["min_x"] for bounds, _, _ in shrubs)
            high_x = max(bounds["max_x"] for bounds, _, _ in shrubs)
            center_x = sum(centers_x) / len(centers_x)
            candidates = (
                (low_x - GROUP_FOOTPRINT_RADIUS - FLOWER_CLEARANCE - 0.05, center_y),
                (center_x, center_y),
                (high_x + GROUP_FOOTPRINT_RADIUS + FLOWER_CLEARANCE + 0.05, center_y),
            )
        else:
            center_x = sum(centers_x) / len(centers_x)
            low_y = min(bounds["min_y"] for bounds, _, _ in shrubs)
            high_y = max(bounds["max_y"] for bounds, _, _ in shrubs)
            center_y = sum(centers_y) / len(centers_y)
            candidates = (
                (center_x, low_y - GROUP_FOOTPRINT_RADIUS - FLOWER_CLEARANCE - 0.05),
                (center_x, center_y),
                (center_x, high_y + GROUP_FOOTPRINT_RADIUS + FLOWER_CLEARANCE + 0.05),
            )

        for candidate_x, candidate_y in candidates:
            placed = False
            for offset_x, offset_y in search_offsets:
                x = candidate_x + offset_x
                y = candidate_y + offset_y
                inside_surface = (
                    x - GROUP_FOOTPRINT_RADIUS >= surface_bounds["min_x"]
                    and x + GROUP_FOOTPRINT_RADIUS <= surface_bounds["max_x"]
                    and y - GROUP_FOOTPRINT_RADIUS >= surface_bounds["min_y"]
                    and y + GROUP_FOOTPRINT_RADIUS <= surface_bounds["max_y"]
                )
                clear_of_scene = not any(
                    circle_intersects_bounds(
                        x,
                        y,
                        GROUP_FOOTPRINT_RADIUS,
                        bounds,
                    )
                    for bounds in exclusions
                )
                clear_of_groups = groups_are_separated(
                    x,
                    y,
                    GROUP_FOOTPRINT_RADIUS,
                    placements,
                )
                if inside_surface and clear_of_scene and clear_of_groups:
                    placements.append((x, y))
                    placed = True
                    break

            if not placed:
                raise RuntimeError(
                    f"Не удалось найти свободное место для группы цветов "
                    f"с внешней стороны '{side}'."
                )

    if len(placements) != FLOWER_GROUP_COUNT:
        raise RuntimeError(
            f"Не удалось подготовить ровно {FLOWER_GROUP_COUNT} групп цветов."
        )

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


def create_flower_materials():
    materials = [
        create_material("TOYS WORLD - Flower Stem Green", STEM_COLOR, 0.82)
    ]
    materials.extend(
        create_material(
            f"TOYS WORLD - Flower Petal {index}",
            color,
            0.78,
        )
        for index, color in enumerate(PETAL_COLORS, start=1)
    )
    materials.append(
        create_material(
            "TOYS WORLD - Flower Center Gold",
            CENTER_COLOR,
            0.78,
        )
    )
    return materials


def mark_created_sphere_faces(bm, created_vertices, material_index):
    created_vertex_set = set(created_vertices)
    for vertex in created_vertices:
        for face in vertex.link_faces:
            if all(linked_vertex in created_vertex_set for linked_vertex in face.verts):
                face.material_index = material_index
                face.smooth = True


def add_ellipsoid(
    bm,
    center,
    scale_long,
    scale_wide,
    scale_depth,
    angle,
    material_index,
    subdivisions,
    rng,
    tilt=0.0,
):
    result = bmesh.ops.create_icosphere(
        bm,
        subdivisions=subdivisions,
        radius=1.0,
    )
    created_vertices = result["verts"]
    cos_angle = math.cos(angle)
    sin_angle = math.sin(angle)
    sin_tilt = math.sin(tilt)
    cos_tilt = math.cos(tilt)

    for vertex in created_vertices:
        source = vertex.co.copy()
        distortion = rng.uniform(0.96, 1.04)
        local_long = source.x * scale_long * distortion
        local_wide = source.y * scale_wide * distortion
        local_depth = source.z * scale_depth * distortion
        vertex.co = (
            center[0] + cos_angle * local_long - sin_angle * local_wide,
            center[1] + sin_angle * local_long + cos_angle * local_wide,
            center[2] + sin_tilt * local_long + cos_tilt * local_depth,
        )

    mark_created_sphere_faces(bm, created_vertices, material_index)


def add_stem(bm, x, y, stem_height, radius, bend_x, bend_y):
    rings = []
    for ring_index in range(STEM_RING_COUNT + 1):
        t = ring_index / STEM_RING_COUNT
        center_x = x + bend_x * math.sin(math.pi * t)
        center_y = y + bend_y * math.sin(math.pi * t)
        ring_radius = radius * (1.0 - 0.18 * t)
        ring = []

        for side_index in range(STEM_SIDE_COUNT):
            angle = math.tau * side_index / STEM_SIDE_COUNT
            ring.append(
                bm.verts.new(
                    (
                        center_x + math.cos(angle) * ring_radius,
                        center_y + math.sin(angle) * ring_radius,
                        t * stem_height,
                    )
                )
            )
        rings.append(ring)

    for ring_index in range(STEM_RING_COUNT):
        for side_index in range(STEM_SIDE_COUNT):
            next_side = (side_index + 1) % STEM_SIDE_COUNT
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

    cap = bm.faces.new(tuple(reversed(rings[0])))
    cap.material_index = 0


def add_flower(bm, x, y, height, petal_material_index, rng):
    head_center_z = height - 0.010
    stem_height = head_center_z
    add_stem(
        bm,
        x,
        y,
        stem_height,
        rng.uniform(0.006, 0.009),
        rng.uniform(-0.012, 0.012),
        rng.uniform(-0.012, 0.012),
    )

    leaf_azimuth = rng.uniform(0.0, math.tau)
    for leaf_index in range(2):
        angle = leaf_azimuth + leaf_index * math.pi
        leaf_height = stem_height * (0.36 if leaf_index == 0 else 0.58)
        leaf_center = (
            x + math.cos(angle) * 0.016,
            y + math.sin(angle) * 0.016,
            leaf_height,
        )
        add_ellipsoid(
            bm,
            leaf_center,
            rng.uniform(0.038, 0.048),
            rng.uniform(0.010, 0.014),
            0.0035,
            angle,
            0,
            LEAF_SPHERE_SUBDIVISIONS,
            rng,
            tilt=0.28,
        )

    petal_count = rng.randint(5, 6)
    petal_orbit = 0.014
    for petal_index in range(petal_count):
        angle = math.tau * petal_index / petal_count + rng.uniform(-0.08, 0.08)
        petal_center = (
            x + math.cos(angle) * petal_orbit,
            y + math.sin(angle) * petal_orbit,
            head_center_z,
        )
        add_ellipsoid(
            bm,
            petal_center,
            rng.uniform(0.019, 0.024),
            rng.uniform(0.010, 0.013),
            0.0055,
            angle,
            petal_material_index,
            PETAL_SPHERE_SUBDIVISIONS,
            rng,
        )

    add_ellipsoid(
        bm,
        (x, y, head_center_z),
        0.012,
        0.012,
        0.010,
        0.0,
        4,
        CENTER_SPHERE_SUBDIVISIONS,
        rng,
    )


def create_flower_group_mesh(name, flower_count, materials, rng):
    bm = bmesh.new()
    petal_colors = [1, 2, 3] * ((flower_count + 2) // 3)
    rng.shuffle(petal_colors)

    for flower_index in range(flower_count):
        angle = rng.uniform(0.0, math.tau)
        offset_radius = rng.uniform(0.0, 0.18)
        x = math.cos(angle) * offset_radius
        y = math.sin(angle) * offset_radius
        height = rng.uniform(MIN_FLOWER_HEIGHT, MAX_FLOWER_HEIGHT)
        add_flower(
            bm,
            x,
            y,
            height,
            petal_colors[flower_index],
            rng,
        )

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    for material in materials:
        mesh.materials.append(material)

    return mesh


def create_flowers():
    if bpy.data.collections.get(COLLECTION_NAME) is not None:
        raise RuntimeError(
            f"Коллекция '{COLLECTION_NAME}' уже существует. "
            "Повторное создание цветов отменено."
        )

    existing_groups = [
        bpy.data.objects.get(f"TOYS_WORLD_Flower_Group_{index:02d}")
        for index in range(1, FLOWER_GROUP_COUNT + 1)
    ]
    if any(existing_groups):
        raise RuntimeError(
            "В сцене уже есть объекты TOYS_WORLD_Flower_Group_XX. "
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
            f"Не найдена коллекция кустарников '{SHRUB_COLLECTION_NAME}'."
        )
    shrub_objects = [
        obj
        for obj in shrub_collection.objects
        if obj.type == "MESH" and obj.name.startswith(SHRUB_OBJECT_PREFIX)
    ]
    if len(shrub_objects) != EXPECTED_SHRUB_COUNT:
        raise RuntimeError(
            f"Ожидалось {EXPECTED_SHRUB_COUNT} кустов, "
            f"найдено: {len(shrub_objects)}."
        )

    tree_collection = bpy.data.collections.get(TREE_COLLECTION_NAME)
    if tree_collection is None:
        raise RuntimeError(
            f"Не найдена коллекция деревьев '{TREE_COLLECTION_NAME}'."
        )
    tree_objects = [
        obj
        for obj in tree_collection.objects
        if obj.type == "MESH" and obj.name.startswith(TREE_OBJECT_PREFIX)
    ]
    if len(tree_objects) != EXPECTED_TREE_COUNT:
        raise RuntimeError(
            f"Ожидалось {EXPECTED_TREE_COUNT} деревьев, "
            f"найдено: {len(tree_objects)}."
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
    shrub_groups = get_shrub_groups(shrub_objects, sand_bounds)
    path_bounds = get_unique_path_bounds(paths)
    tree_bounds = [get_world_bounds(tree) for tree in tree_objects]
    placements = make_flower_group_placements(
        shrub_groups,
        path_bounds,
        tree_bounds,
        sand_bounds,
        surface_bounds,
    )

    rng = random.Random(RANDOM_SEED)
    group_flower_counts = [
        rng.randint(FLOWERS_PER_GROUP_MIN, FLOWERS_PER_GROUP_MAX)
        for _ in range(FLOWER_GROUP_COUNT)
    ]
    materials = create_flower_materials()
    collection = bpy.data.collections.new(COLLECTION_NAME)
    scene.collection.children.link(collection)
    base_z = surface_bounds["max_z"] + 0.005

    for index, (placement, flower_count) in enumerate(
        zip(placements, group_flower_counts),
        start=1,
    ):
        mesh = create_flower_group_mesh(
            f"TOYS_WORLD_Flower_Group_{index:02d}_Mesh",
            flower_count,
            materials,
            rng,
        )
        group = bpy.data.objects.new(
            f"TOYS_WORLD_Flower_Group_{index:02d}",
            mesh,
        )
        group.location = (placement[0], placement[1], base_z)
        collection.objects.link(group)

    print(
        f"TOYS WORLD: создано {FLOWER_GROUP_COUNT} групп и "
        f"{sum(group_flower_counts)} цветов; учтены {len(path_bounds)} "
        "уникальных границ дорожек, кустарники и деревья."
    )


create_flowers()