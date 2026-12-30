import bpy
from mathutils import Vector


CAMERA_NAME = "TOYS_WORLD_Camera_01"
CAMERA_DATA_NAME = "TOYS_WORLD_Camera_01_Data"
PLATFORM_NAME = "TOYS_WORLD_Ground.004"
BENCH_COLLECTION_NAME = "TOYS_WORLD_Bench"
TREE_PREFIX = "TOYS_WORLD_Tree_"
SHRUB_PREFIX = "TOYS_WORLD_Shrub_"
FLOWER_PREFIX = "TOYS_WORLD_Flower_Group_"
PATH_PREFIX = "TOYS_WORLD_Path_"

FRAME_MARGIN = 0.86
CAMERA_VIEW_DIRECTION = Vector((1.0, -1.0, 0.65)).normalized()


def get_world_bounds(obj):
    corners = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    return {
        "min_x": min(point.x for point in corners),
        "max_x": max(point.x for point in corners),
        "min_y": min(point.y for point in corners),
        "max_y": max(point.y for point in corners),
        "min_z": min(point.z for point in corners),
        "max_z": max(point.z for point in corners),
    }


def combine_bounds(objects):
    object_bounds = [get_world_bounds(obj) for obj in objects]
    return {
        key: min(bounds[key] for bounds in object_bounds)
        if key.startswith("min_")
        else max(bounds[key] for bounds in object_bounds)
        for key in ("min_x", "max_x", "min_y", "max_y", "min_z", "max_z")
    }


def get_bounds_corners(bounds):
    return [
        Vector((x, y, z))
        for x in (bounds["min_x"], bounds["max_x"])
        for y in (bounds["min_y"], bounds["max_y"])
        for z in (bounds["min_z"], bounds["max_z"])
    ]


def require_named_objects(scene, prefix, description):
    objects = [
        obj
        for obj in scene.objects
        if obj.name.startswith(prefix)
    ]
    if not objects:
        raise RuntimeError(
            f"Не найдены объекты категории '{description}' "
            f"с префиксом '{prefix}'."
        )
    return objects


def collect_framing_objects(scene, platform):
    bench_collection = bpy.data.collections.get(BENCH_COLLECTION_NAME)
    if bench_collection is None or not bench_collection.objects:
        raise RuntimeError(
            f"Не найдена непустая коллекция скамейки "
            f"'{BENCH_COLLECTION_NAME}'."
        )

    paths = require_named_objects(scene, PATH_PREFIX, "дорожки")
    trees = require_named_objects(scene, TREE_PREFIX, "деревья")
    shrubs = require_named_objects(scene, SHRUB_PREFIX, "кустарники")
    flowers = require_named_objects(scene, FLOWER_PREFIX, "цветы")

    return (
        [platform]
        + list(bench_collection.objects)
        + paths
        + trees
        + shrubs
        + flowers
    )


def calculate_camera_distance(target, bounds, camera_data, scene, view_direction):
    frame_corners = get_bounds_corners(bounds)
    rotation = view_direction.to_track_quat("-Z", "Y")
    screen_right = rotation @ Vector((1.0, 0.0, 0.0))
    screen_up = rotation @ Vector((0.0, 1.0, 0.0))
    sensor_width = camera_data.sensor_width
    aspect_ratio = scene.render.resolution_x / scene.render.resolution_y
    sensor_height = sensor_width / aspect_ratio
    horizontal_tangent = (
        sensor_width * 0.5 / camera_data.lens * FRAME_MARGIN
    )
    vertical_tangent = (
        sensor_height * 0.5 / camera_data.lens * FRAME_MARGIN
    )

    required_distance = 1.0
    minimum_depth_offset = 0.0
    for corner in frame_corners:
        offset = corner - target
        screen_x = offset.dot(screen_right)
        screen_y = offset.dot(screen_up)
        depth_offset = offset.dot(view_direction)
        minimum_depth_offset = min(minimum_depth_offset, depth_offset)
        required_distance = max(
            required_distance,
            abs(screen_x) / horizontal_tangent - depth_offset,
            abs(screen_y) / vertical_tangent - depth_offset,
        )

    return max(required_distance, 1.0 - minimum_depth_offset)


def setup_camera():
    if bpy.data.objects.get(CAMERA_NAME) is not None:
        raise RuntimeError(
            f"Объект камеры '{CAMERA_NAME}' уже существует. "
            "Повторное создание камеры отменено."
        )

    scene = bpy.context.scene
    platform = scene.objects.get(PLATFORM_NAME)
    if platform is None:
        raise RuntimeError(
            f"Не найдена песочная площадка '{PLATFORM_NAME}'."
        )

    framing_objects = collect_framing_objects(scene, platform)
    framing_bounds = combine_bounds(framing_objects)
    platform_bounds = get_world_bounds(platform)
    target = Vector(
        (
            (platform_bounds["min_x"] + platform_bounds["max_x"]) * 0.5,
            (platform_bounds["min_y"] + platform_bounds["max_y"]) * 0.5,
            (platform_bounds["min_z"] + platform_bounds["max_z"]) * 0.5,
        )
    )

    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100

    camera_data = bpy.data.cameras.new(CAMERA_DATA_NAME)
    camera_data.lens = 35.0
    camera_data.sensor_fit = "HORIZONTAL"

    distance = calculate_camera_distance(
        target,
        framing_bounds,
        camera_data,
        scene,
        -CAMERA_VIEW_DIRECTION,
    )
    camera = bpy.data.objects.new(CAMERA_NAME, camera_data)
    camera.location = target + CAMERA_VIEW_DIRECTION * distance
    camera.rotation_euler = (-CAMERA_VIEW_DIRECTION).to_track_quat(
        "-Z",
        "Y",
    ).to_euler()
    scene.collection.objects.link(camera)
    scene.camera = camera

    print(
        f"TOYS WORLD: камера '{CAMERA_NAME}' создана; "
        "35 мм, 1920 × 1080, кадр включает площадку и декор."
    )


setup_camera()