import math
import random

import bpy
from mathutils import Vector


COLLECTION_NAME = "TOYS_WORLD_Grass"
LANDSCAPE_OBJECT_NAME = "TOYS_WORLD_Landscape_Surface"
SAND_PLATFORM_NAME = "TOYS_WORLD_Ground.004"
GRASS_OBJECT_NAME = "TOYS_WORLD_Grass_Mesh"

GRASS_DENSITY = 4.0
BLADES_PER_TUFT = 7

MIN_BLADE_HEIGHT = 0.08
MAX_BLADE_HEIGHT = 0.20
MIN_TUFT_BASE_RADIUS = 0.03
MAX_TUFT_BASE_RADIUS = 0.05
EXCLUSION_MARGIN = 0.08
RANDOM_SEED = 2026


def get_world_bounds(obj):
    world_corners = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    return {
        "min_x": min(point.x for point in world_corners),
        "max_x": max(point.x for point in world_corners),
        "min_y": min(point.y for point in world_corners),
        "max_y": max(point.y for point in world_corners),
        "max_z": max(point.z for point in world_corners),
    }


def is_inside_exclusion(x, y, bounds):
    return (
        bounds["min_x"] - EXCLUSION_MARGIN
        <= x
        <= bounds["max_x"] + EXCLUSION_MARGIN
        and bounds["min_y"] - EXCLUSION_MARGIN
        <= y
        <= bounds["max_y"] + EXCLUSION_MARGIN
    )


def create_grass_material(name, color):
    material = bpy.data.materials.new(name=name)
    material.diffuse_color = color
    material.use_nodes = True

    shader = material.node_tree.nodes.get("Principled BSDF")
    if shader is None:
        raise RuntimeError(f"Не удалось создать шейдер материала '{name}'.")

    shader.inputs["Base Color"].default_value = color
    shader.inputs["Roughness"].default_value = 0.85
    return material


def build_grass_geometry(surface_bounds, exclusion_bounds):
    rng = random.Random(RANDOM_SEED)
    area = (
        (surface_bounds["max_x"] - surface_bounds["min_x"])
        * (surface_bounds["max_y"] - surface_bounds["min_y"])
    )
    candidate_count = int(area * GRASS_DENSITY)

    vertices = []
    faces = []
    material_indices = []

    for _ in range(candidate_count):
        x = rng.uniform(surface_bounds["min_x"], surface_bounds["max_x"])
        y = rng.uniform(surface_bounds["min_y"], surface_bounds["max_y"])

        if any(is_inside_exclusion(x, y, bounds) for bounds in exclusion_bounds):
            continue

        base_z = surface_bounds["max_z"] + 0.005

        for _ in range(BLADES_PER_TUFT):
            base_angle = rng.uniform(0.0, math.tau)
            base_radius = rng.uniform(
                MIN_TUFT_BASE_RADIUS,
                MAX_TUFT_BASE_RADIUS,
            )
            base_x = x + math.cos(base_angle) * base_radius
            base_y = y + math.sin(base_angle) * base_radius
            angle = base_angle + rng.uniform(-0.75, 0.75)
            half_width = rng.uniform(0.012, 0.022)
            height = rng.uniform(MIN_BLADE_HEIGHT, MAX_BLADE_HEIGHT)
            lean = rng.uniform(0.025, 0.055)
            curve = rng.uniform(-0.05, 0.05)

            side_x = -math.sin(angle) * half_width
            side_y = math.cos(angle) * half_width
            direction_x = math.cos(angle)
            direction_y = math.sin(angle)
            bend_x = -direction_y * curve
            bend_y = direction_x * curve

            middle_x = base_x + direction_x * lean * 0.4 + bend_x * 0.35
            middle_y = base_y + direction_y * lean * 0.4 + bend_y * 0.35
            tip_x = base_x + direction_x * lean + bend_x
            tip_y = base_y + direction_y * lean + bend_y

            first_vertex = len(vertices)
            vertices.extend(
                [
                    (base_x - side_x, base_y - side_y, base_z),
                    (base_x + side_x, base_y + side_y, base_z),
                    (
                        middle_x - side_x * 0.65,
                        middle_y - side_y * 0.65,
                        base_z + height * 0.52,
                    ),
                    (
                        middle_x + side_x * 0.65,
                        middle_y + side_y * 0.65,
                        base_z + height * 0.52,
                    ),
                    (
                        tip_x - side_x * 0.08,
                        tip_y - side_y * 0.08,
                        base_z + height,
                    ),
                    (
                        tip_x + side_x * 0.08,
                        tip_y + side_y * 0.08,
                        base_z + height,
                    ),
                ]
            )
            faces.extend(
                [
                    (
                        first_vertex,
                        first_vertex + 1,
                        first_vertex + 3,
                        first_vertex + 2,
                    ),
                    (
                        first_vertex + 2,
                        first_vertex + 3,
                        first_vertex + 5,
                        first_vertex + 4,
                    ),
                ]
            )
            shade_index = rng.randrange(3)
            material_indices.extend((shade_index, shade_index))

    if not faces:
        raise RuntimeError(
            "Не осталось свободного места для травы после исключения "
            "песочной площадки и дорожек."
        )

    return vertices, faces, material_indices


def create_grass():
    if bpy.data.collections.get(COLLECTION_NAME) is not None:
        raise RuntimeError(
            f"Коллекция '{COLLECTION_NAME}' уже существует. "
            "Повторное создание травы отменено."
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

    paths = [
        obj
        for obj in scene.objects
        if obj.type == "MESH" and obj.name.startswith("TOYS_WORLD_Path_")
    ]
    if not paths:
        raise RuntimeError(
            "Не найдены дорожки с именами, начинающимися на "
            "'TOYS_WORLD_Path_'."
        )

    surface_bounds = get_world_bounds(landscape)
    exclusion_bounds = [get_world_bounds(sand_platform)]
    exclusion_bounds.extend(get_world_bounds(path) for path in paths)

    vertices, faces, material_indices = build_grass_geometry(
        surface_bounds,
        exclusion_bounds,
    )

    materials = [
        create_grass_material(
            "TOYS WORLD - Muted Grass Dark",
            (0.22, 0.34, 0.12, 1.0),
        ),
        create_grass_material(
            "TOYS WORLD - Muted Grass",
            (0.32, 0.45, 0.16, 1.0),
        ),
        create_grass_material(
            "TOYS WORLD - Muted Grass Light",
            (0.43, 0.54, 0.21, 1.0),
        ),
    ]

    mesh = bpy.data.meshes.new("TOYS_WORLD_Grass_MeshData")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()

    for material in materials:
        mesh.materials.append(material)

    for polygon, material_index in zip(mesh.polygons, material_indices):
        polygon.material_index = material_index

    collection = bpy.data.collections.new(COLLECTION_NAME)
    scene.collection.children.link(collection)

    grass_object = bpy.data.objects.new(GRASS_OBJECT_NAME, mesh)
    collection.objects.link(grass_object)

    print(
        f"TOYS WORLD: создано {len(faces) // (BLADES_PER_TUFT * 2)} "
        "пучков травы; "
        f"исключены площадка '{sand_platform.name}' и {len(paths)} дорожек."
    )


create_grass()