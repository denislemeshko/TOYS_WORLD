import math
import random

import bmesh
import bpy
from mathutils import Vector


COLLECTION_NAME = "TOYS_WORLD_Shrubs"
LANDSCAPE_OBJECT_NAME = "TOYS_WORLD_Landscape_Surface"
SAND_PLATFORM_NAME = "TOYS_WORLD_Ground.004"
PATH_PREFIX = "TOYS_WORLD_Path_"
SHRUB_COUNT = 8

MIN_SHRUB_HEIGHT = 0.50
MAX_SHRUB_HEIGHT = 0.80
MIN_SHRUB_RADIUS = 0.42
MAX_SHRUB_RADIUS = 0.58
CLEARANCE = 0.12
MIN_LOBES_PER_SHRUB = 5
MAX_LOBES_PER_SHRUB = 7
ICOSPHERE_SUBDIVISIONS = 3

RANDOM_SEED = 20261230

MATERIAL_COLORS = (
    (0.23, 0.34, 0.15, 1.0),
    (0.34, 0.46, 0.20, 1.0),
    (0.48, 0.57, 0.28, 1.0),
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


def circle_intersects_bounds(x, y, radius, bounds):
    nearest_x = max(bounds["min_x"] - x, 0.0, x - bounds["max_x"])
    nearest_y = max(bounds["min_y"] - y, 0.0, y - bounds["max_y"])
    padded_radius = radius + CLEARANCE
    return nearest_x * nearest_x + nearest_y * nearest_y < padded_radius**2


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


def shrubs_are_separated(x, y, radius, placements):
    min_distance_padding = CLEARANCE
    for other_x, other_y, _, other_radius in placements:
        min_distance = radius + other_radius + min_distance_padding
        if (x - other_x) ** 2 + (y - other_y) ** 2 < min_distance**2:
            return False
    return True


def make_shrub_placements(path_bounds, sand_bounds, surface_bounds, shrub_specs):
    if len(shrub_specs) != SHRUB_COUNT:
        raise RuntimeError(f"Для размещения требуется ровно {SHRUB_COUNT} кустов.")

    exclusions = [sand_bounds] + path_bounds
    placements = []
    sides = (
        ("north", 1.0),
        ("south", -1.0),
        ("east", 1.0),
        ("west", -1.0),
    )
    x_span = surface_bounds["max_x"] - surface_bounds["min_x"]
    y_span = surface_bounds["max_y"] - surface_bounds["min_y"]
    max_search_steps = int(math.ceil(max(x_span, y_span) / 0.1))

    for side, direction in sides:
        for fraction in (0.32, 0.68):
            spec = shrub_specs[len(placements)]
            if side in ("north", "south"):
                x = sand_bounds["min_x"] + (
                    sand_bounds["max_x"] - sand_bounds["min_x"]
                ) * fraction
                edge_y = (
                    sand_bounds["max_y"]
                    if side == "north"
                    else sand_bounds["min_y"]
                )
                y = edge_y + direction * (
                    spec["radius"] + CLEARANCE + 0.05
                )
                move_x, move_y = 0.0, direction * 0.1
            else:
                y = sand_bounds["min_y"] + (
                    sand_bounds["max_y"] - sand_bounds["min_y"]
                ) * fraction
                edge_x = (
                    sand_bounds["max_x"]
                    if side == "east"
                    else sand_bounds["min_x"]
                )
                x = edge_x + direction * (
                    spec["radius"] + CLEARANCE + 0.05
                )
                move_x, move_y = direction * 0.1, 0.0

            for _ in range(max_search_steps):
                inside_surface = (
                    x - spec["radius"] >= surface_bounds["min_x"]
                    and x + spec["radius"] <= surface_bounds["max_x"]
                    and y - spec["radius"] >= surface_bounds["min_y"]
                    and y + spec["radius"] <= surface_bounds["max_y"]
                )
                clear_of_scene = not any(
                    circle_intersects_bounds(x, y, spec["radius"], exclusion)
                    for exclusion in exclusions
                )
                clear_of_shrubs = shrubs_are_separated(
                    x,
                    y,
                    spec["radius"],
                    placements,
                )
                if inside_surface and clear_of_scene and clear_of_shrubs:
                    placements.append(
                        (x, y, spec["height"], spec["radius"])
                    )
                    break

                x += move_x
                y += move_y
            else:
                raise RuntimeError(
                    f"Не удалось разместить куст на стороне '{side}' "
                    "без пересечения с препятствиями или другими кустами."
                )

    if len(placements) != SHRUB_COUNT:
        raise RuntimeError("Не удалось подготовить ровно 8 мест для кустарников.")

    return placements


def create_shrub_materials():
    materials = []
    for index, color in enumerate(MATERIAL_COLORS, start=1):
        material = bpy.data.materials.new(
            name=f"TOYS WORLD - Shrub Green {index}"
        )
        material.diffuse_color = color
        material.use_nodes = True

        shader = material.node_tree.nodes.get("Principled BSDF")
        if shader is None:
            raise RuntimeError(
                f"Не удалось создать шейдер материала '{material.name}'."
            )

        shader.inputs["Base Color"].default_value = color
        shader.inputs["Roughness"].default_value = 0.88
        materials.append(material)

    return materials


def create_shrub_mesh(name, height, radius, materials, rng):
    bm = bmesh.new()
    lobe_count = rng.randint(MIN_LOBES_PER_SHRUB, MAX_LOBES_PER_SHRUB)
    lobe_specs = [
        (0.0, 0.0, 0.48 * height, 0.52 * radius, 0.48 * radius, 0.38 * height),
        (
            rng.uniform(-0.05, 0.05) * radius,
            rng.uniform(-0.05, 0.05) * radius,
            0.76 * height,
            0.36 * radius,
            0.34 * radius,
            0.24 * height,
        ),
        (
            rng.uniform(-0.04, 0.04) * radius,
            rng.uniform(-0.04, 0.04) * radius,
            0.24 * height,
            0.34 * radius,
            0.32 * radius,
            0.24 * height,
        ),
    ]

    satellite_count = lobe_count - len(lobe_specs)
    start_angle = rng.uniform(0.0, math.tau)
    for index in range(satellite_count):
        angle = (
            start_angle
            + math.tau * index / satellite_count
            + rng.uniform(-0.30, 0.30)
        )
        center_distance = rng.uniform(0.48, 0.58) * radius
        lobe_radius = radius - center_distance - rng.uniform(0.0, 0.025) * radius
        center_z = rng.uniform(0.38, 0.64) * height
        half_height = min(
            rng.uniform(0.18, 0.27) * height,
            center_z,
            height - center_z,
        )
        lobe_specs.append(
            (
                math.cos(angle) * center_distance,
                math.sin(angle) * center_distance,
                center_z,
                lobe_radius * rng.uniform(0.88, 1.0),
                lobe_radius * rng.uniform(0.88, 1.0),
                half_height,
            )
        )

    min_z = float("inf")
    max_z = float("-inf")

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
            directional_bulge = max(
                0.0,
                source.x * lobe_x + source.y * lobe_y,
            )
            distortion = rng.uniform(0.94, 1.0) * (
                1.0 - 0.04 * directional_bulge
            )
            vertex.co = (
                center_x + source.x * radius_x * distortion,
                center_y + source.y * radius_y * distortion,
                center_z + source.z * half_height * distortion,
            )
            min_z = min(min_z, vertex.co.z)
            max_z = max(max_z, vertex.co.z)

    z_range = max_z - min_z
    for vertex in bm.verts:
        vertex.co.z = ((vertex.co.z - min_z) / z_range) * height

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    for material in materials:
        mesh.materials.append(material)

    for polygon in mesh.polygons:
        face_height = polygon.center.z / height
        if face_height < 0.30:
            polygon.material_index = 0
        elif face_height > 0.68 and rng.random() < 0.72:
            polygon.material_index = 2
        else:
            polygon.material_index = 1
        polygon.use_smooth = True

    return mesh


def create_shrubs():
    if bpy.data.collections.get(COLLECTION_NAME) is not None:
        raise RuntimeError(
            f"Коллекция '{COLLECTION_NAME}' уже существует. "
            "Повторное создание кустарников отменено."
        )

    existing_shrubs = [
        bpy.data.objects.get(f"TOYS_WORLD_Shrub_{index:02d}")
        for index in range(1, SHRUB_COUNT + 1)
    ]
    if any(existing_shrubs):
        raise RuntimeError(
            "В сцене уже есть объекты кустарников TOYS_WORLD_Shrub_XX. "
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

    paths = sorted(
        (
            obj
            for obj in scene.objects
            if obj.type == "MESH" and obj.name.startswith(PATH_PREFIX)
        ),
        key=lambda obj: obj.name,
    )
    if not paths:
        raise RuntimeError(
            f"Не найдены дорожки с именами, начинающимися на '{PATH_PREFIX}'."
        )
    path_bounds = get_unique_path_bounds(paths)

    rng = random.Random(RANDOM_SEED)
    shrub_specs = [
        {
            "height": rng.uniform(MIN_SHRUB_HEIGHT, MAX_SHRUB_HEIGHT),
            "radius": rng.uniform(MIN_SHRUB_RADIUS, MAX_SHRUB_RADIUS),
        }
        for _ in range(SHRUB_COUNT)
    ]
    placements = make_shrub_placements(
        path_bounds,
        get_world_bounds(sand_platform),
        get_world_bounds(landscape),
        shrub_specs,
    )

    materials = create_shrub_materials()
    collection = bpy.data.collections.new(COLLECTION_NAME)
    scene.collection.children.link(collection)
    base_z = get_world_bounds(landscape)["max_z"] + 0.005

    for index, (x, y, height, radius) in enumerate(placements, start=1):
        mesh = create_shrub_mesh(
            f"TOYS_WORLD_Shrub_{index:02d}_Mesh",
            height,
            radius,
            materials,
            rng,
        )
        shrub = bpy.data.objects.new(f"TOYS_WORLD_Shrub_{index:02d}", mesh)
        shrub.location = (x, y, base_z)
        collection.objects.link(shrub)

    print(
        f"TOYS WORLD: создано {SHRUB_COUNT} кустарников высотой "
        f"{MIN_SHRUB_HEIGHT:.2f}–{MAX_SHRUB_HEIGHT:.2f} м; "
        f"учтены {len(path_bounds)} уникальных границ дорожек; "
        f"площадка '{sand_platform.name}' исключена."
    )


create_shrubs()