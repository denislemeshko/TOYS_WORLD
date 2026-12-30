import bpy

COLLECTION_NAME = "TOYS_WORLD_Environment"
OBJECT_NAME = "TOYS_WORLD_Ground"

# Используем уже созданную коллекцию.
collection = bpy.data.collections.get(COLLECTION_NAME)

if collection is None:
    raise RuntimeError("Environment collection not found")



# Создаём площадку.
bpy.ops.mesh.primitive_plane_add(
    size=2,
    location=(0, 0, 0)
)

ground = bpy.context.object
ground.name = OBJECT_NAME
ground.scale = (4, 3, 1)

# Перемещаем площадку в коллекцию окружения.
for col in list(ground.users_collection):
    col.objects.unlink(ground)

collection.objects.link(ground)

print("TOYS WORLD: Ground created!")
# Материал песочного основания.
material = bpy.data.materials.new("TOYS WORLD - Warm Sand")
material.diffuse_color = (0.55, 0.42, 0.27, 1.0)

ground.data.materials.clear()
ground.data.materials.append(material)

print("TOYS WORLD: Sand material assigned!")
# Дорожка вокруг площадки.
# Дорожка вокруг площадки — четыре отдельные полосы.
path_material = bpy.data.materials.get("TOYS WORLD - Path")

if path_material is None:
    path_material = bpy.data.materials.new("TOYS WORLD - Path")
    path_material.diffuse_color = (0.32, 0.25, 0.17, 1.0)

path_parts = [
    ("North", (0, 3.5, 0.02), (10, 1, 1)),
    ("South", (0, -3.5, 0.02), (10, 1, 1)),
    ("East", (4.5, 0, 0.02), (1, 6, 1)),
    ("West", (-4.5, 0, 0.02), (1, 6, 1)),
]

for name, location, scale in path_parts:
    bpy.ops.mesh.primitive_plane_add(size=2, location=location)
    path = bpy.context.object
    path.name = f"TOYS_WORLD_Path_{name}"
    path.scale = scale
    path.data.materials.append(path_material)

    for col in list(path.users_collection):
        col.objects.unlink(path)

    collection.objects.link(path)

print("TOYS WORLD: Surrounding path created!")

# Процедурная фактура мелкого гравия.
import bpy

material = bpy.data.materials.get("TOYS WORLD - Path")

if material is None:
    raise RuntimeError("Path material not found")

material.use_nodes = True

nodes = material.node_tree.nodes
links = material.node_tree.links

shader = nodes.get("Principled BSDF")

noise = nodes.new("ShaderNodeTexNoise")
noise.name = "TW_Gravel_Noise"
noise.inputs["Scale"].default_value = 35.0
noise.inputs["Detail"].default_value = 3.0
noise.inputs["Roughness"].default_value = 0.8

ramp = nodes.new("ShaderNodeValToRGB")
ramp.name = "TW_Gravel_Color"
ramp.color_ramp.elements[0].color = (0.12, 0.09, 0.055, 1)
ramp.color_ramp.elements[1].color = (0.42, 0.34, 0.23, 1)

bump = nodes.new("ShaderNodeBump")
bump.name = "TW_Gravel_Bump"
bump.inputs["Strength"].default_value = 0.2
bump.inputs["Distance"].default_value = 0.025

links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
links.new(noise.outputs["Fac"], bump.inputs["Height"])
links.new(bump.outputs["Normal"], shader.inputs["Normal"])

print("TOYS WORLD: Gravel texture created!")