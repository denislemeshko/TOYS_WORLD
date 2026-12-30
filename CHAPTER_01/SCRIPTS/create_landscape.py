import bpy
from mathutils import Vector


COLLECTION_NAME = "TOYS_WORLD_Landscape"
MATERIAL_NAME = "TOYS_WORLD_Landscape_Material"
LANDSCAPE_SIZE = 40.0
HEIGHT_BELOW_PLATFORM = 0.05

PLATFORM_KEYWORDS = (
    "sand",
    "пес",
    "площад",
    "platform",
    "ground",
)


def find_sand_platform():
    """Find the sand platform by its exact object name in the active scene."""
    platform = bpy.context.scene.objects.get("TOYS_WORLD_Ground.004")
    if platform is None:
        raise RuntimeError(
            "Не удалось найти объект 'TOYS_WORLD_Ground.004' в текущей сцене."
        )
    return platform


def get_world_bounds(obj):
    """Return the object's world-space bounding box coordinates."""
    world_corners = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    return {
        "min_x": min(point.x for point in world_corners),
        "max_x": max(point.x for point in world_corners),
        "min_y": min(point.y for point in world_corners),
        "max_y": max(point.y for point in world_corners),
        "max_z": max(point.z for point in world_corners),
    }


def create_landscape_material():
    """Create a new procedural grass-and-sand material."""
    material = bpy.data.materials.new(name=MATERIAL_NAME)
    material.diffuse_color = (0.32, 0.38, 0.20, 1.0)
    material.use_nodes = True

    nodes = material.node_tree.nodes
    nodes.clear()

    output = nodes.new("ShaderNodeOutputMaterial")
    output.location = (620, 40)

    shader = nodes.new("ShaderNodeBsdfPrincipled")
    shader.location = (360, 40)
    shader.inputs["Roughness"].default_value = 0.9

    coordinates = nodes.new("ShaderNodeTexCoord")
    coordinates.location = (-620, 80)

    noise = nodes.new("ShaderNodeTexNoise")
    noise.location = (-390, 80)
    noise.inputs["Scale"].default_value = 5.0
    noise.inputs["Detail"].default_value = 3.0
    noise.inputs["Roughness"].default_value = 0.7

    color_ramp = nodes.new("ShaderNodeValToRGB")
    color_ramp.location = (-120, 180)
    ramp = color_ramp.color_ramp
    ramp.elements[0].position = 0.28
    ramp.elements[0].color = (0.20, 0.27, 0.12, 1.0)
    ramp.elements[1].position = 0.72
    ramp.elements[1].color = (0.55, 0.43, 0.25, 1.0)
    middle = ramp.elements.new(0.5)
    middle.color = (0.39, 0.40, 0.22, 1.0)

    bump = nodes.new("ShaderNodeBump")
    bump.location = (100, -100)
    bump.inputs["Strength"].default_value = 0.18
    bump.inputs["Distance"].default_value = 0.04

    links = material.node_tree.links
    links.new(coordinates.outputs["Generated"], noise.inputs["Vector"])
    links.new(noise.outputs["Fac"], color_ramp.inputs["Fac"])
    links.new(color_ramp.outputs["Color"], shader.inputs["Base Color"])
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    links.new(shader.outputs["BSDF"], output.inputs["Surface"])

    return material


def create_landscape():
    if bpy.data.collections.get(COLLECTION_NAME) is not None:
        raise RuntimeError(
            f"Коллекция '{COLLECTION_NAME}' уже существует. "
            "Повторное создание территории отменено."
        )

    platform = find_sand_platform()
    platform_bounds = get_world_bounds(platform)
    center_x = (platform_bounds["min_x"] + platform_bounds["max_x"]) / 2
    center_y = (platform_bounds["min_y"] + platform_bounds["max_y"]) / 2
    landscape_z = platform_bounds["max_z"] - HEIGHT_BELOW_PLATFORM

    collection = bpy.data.collections.new(COLLECTION_NAME)
    bpy.context.scene.collection.children.link(collection)

    half_size = LANDSCAPE_SIZE / 2
    vertices = [
        (-half_size, -half_size, 0.0),
        (half_size, -half_size, 0.0),
        (half_size, half_size, 0.0),
        (-half_size, half_size, 0.0),
    ]
    faces = [(0, 1, 2, 3)]

    mesh = bpy.data.meshes.new("TOYS_WORLD_Landscape_Mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()

    landscape = bpy.data.objects.new("TOYS_WORLD_Landscape_Surface", mesh)
    collection.objects.link(landscape)
    landscape.location = (center_x, center_y, landscape_z)
    landscape.data.materials.append(create_landscape_material())

    print(
        "TOYS WORLD: территория 40 x 40 м создана "
        f"на {HEIGHT_BELOW_PLATFORM:.2f} м ниже '{platform.name}'."
    )


create_landscape()