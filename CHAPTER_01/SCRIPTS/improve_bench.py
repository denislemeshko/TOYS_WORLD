
import bpy

material = bpy.data.materials.get("TOYS WORLD - Honey Wood")

if material is None:
    raise RuntimeError("Honey Wood material not found")

material.use_nodes = True
nodes = material.node_tree.nodes
links = material.node_tree.links

shader = nodes.get("Principled BSDF")

if shader is None:
    raise RuntimeError("Principled BSDF not found")

# Удаляем предыдущую процедурную текстуру.
for node in list(nodes):
    if node.name.startswith("TW_Wood_"):
        nodes.remove(node)

# Координаты текстуры.
texcoord = nodes.new("ShaderNodeTexCoord")
texcoord.name = "TW_Wood_Coordinates"

mapping = nodes.new("ShaderNodeVectorMath")
mapping.name = "TW_Wood_Mapping"
mapping.operation = "MULTIPLY"
mapping.inputs[1].default_value = (2.0, 18.0, 18.0)

# Волокна дерева.
wave = nodes.new("ShaderNodeTexWave")
wave.name = "TW_Wood_Wave"
wave.wave_type = "BANDS"
wave.bands_direction = "Y"
wave.inputs["Scale"].default_value = 3.0
wave.inputs["Distortion"].default_value = 4.0
wave.inputs["Detail"].default_value = 2.0

# Два близких оттенка медового дерева.
ramp = nodes.new("ShaderNodeValToRGB")
ramp.name = "TW_Wood_Color"

ramp.color_ramp.elements[0].position = 0.25
ramp.color_ramp.elements[0].color = (0.25, 0.12, 0.045, 1.0)

ramp.color_ramp.elements[1].position = 0.75
ramp.color_ramp.elements[1].color = (0.58, 0.34, 0.15, 1.0)

# Лёгкий рельеф.
bump = nodes.new("ShaderNodeBump")
bump.name = "TW_Wood_Bump"
bump.inputs["Strength"].default_value = 0.08
bump.inputs["Distance"].default_value = 0.012

# Соединяем узлы.
links.new(texcoord.outputs["Generated"], mapping.inputs[0])
links.new(mapping.outputs["Vector"], wave.inputs["Vector"])
links.new(wave.outputs["Color"], ramp.inputs["Fac"])
links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
links.new(wave.outputs["Color"], bump.inputs["Height"])
links.new(bump.outputs["Normal"], shader.inputs["Normal"])

print("TOYS WORLD: Honey Wood grain created!")
