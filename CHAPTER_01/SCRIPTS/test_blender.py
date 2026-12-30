import bpy  # pyright: ignore[reportMissingImports]

print("TOYS WORLD: Blender connection OK!")

# Создаём куб
bpy.ops.mesh.primitive_cube_add(
    size=2,
    location=(0, 0, 1)
)

cube = bpy.context.object
cube.name = "TOYS_WORLD_TEST_CUBE"