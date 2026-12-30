import bpy  # type: ignore[import-not-found]


COLLECTION_NAME = "TOYS_WORLD_Bench"
OFFSET_X = 4.0

# Не продолжаем, если коллекция скамейки уже есть.
if COLLECTION_NAME in bpy.data.collections:
    raise RuntimeError(
        f"Коллекция '{COLLECTION_NAME}' уже существует. "
        "Переименуйте или удалите её вручную перед запуском."
    )

# Создаём отдельную коллекцию и добавляем её в сцену.
bench_collection = bpy.data.collections.new(COLLECTION_NAME)
bpy.context.scene.collection.children.link(bench_collection)


def create_material(name, color):
    """Создаёт матовый материал заданного цвета."""
    material = bpy.data.materials.new(name=name)
    material.diffuse_color = color
    material.use_nodes = True

    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Roughness"].default_value = 0.82

    return material


def create_block(name, dimensions, location, material):
    """Создаёт скошенный прямоугольный деревянный брусок."""
    half_x = dimensions[0] / 2
    half_y = dimensions[1] / 2
    half_z = dimensions[2] / 2

    vertices = [
        (-half_x, -half_y, -half_z),
        ( half_x, -half_y, -half_z),
        ( half_x,  half_y, -half_z),
        (-half_x,  half_y, -half_z),
        (-half_x, -half_y,  half_z),
        ( half_x, -half_y,  half_z),
        ( half_x,  half_y,  half_z),
        (-half_x,  half_y,  half_z),
    ]

    faces = [
        (0, 3, 2, 1),
        (4, 5, 6, 7),
        (0, 1, 5, 4),
        (1, 2, 6, 5),
        (2, 3, 7, 6),
        (3, 0, 4, 7),
    ]

    mesh = bpy.data.meshes.new(f"{name}_Mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.materials.append(material)

    obj = bpy.data.objects.new(name, mesh)
    bench_collection.objects.link(obj)
    obj.location = (location[0] + OFFSET_X, location[1], location[2])

    bevel = obj.modifiers.new("Soft edges", "BEVEL")
    bevel.width = 0.025
    bevel.segments = 3

    obj.modifiers.new("Weighted corner normals", "WEIGHTED_NORMAL")

    return obj


wood = create_material(
    "TOYS WORLD - Honey Wood",
    (0.48, 0.25, 0.10, 1.0),
)

wood_dark = create_material(
    "TOYS WORLD - Dark Wood",
    (0.28, 0.12, 0.045, 1.0),
)

# Две широкие доски сиденья.
create_block("Bench_Seat_Front", (2.4, 0.24, 0.12), (0, -0.13, 0.82), wood)
create_block("Bench_Seat_Back",  (2.4, 0.24, 0.12), (0,  0.13, 0.82), wood)

# Передние ножки.
for x in (-0.94, 0.94):
    create_block(
        f"Bench_Front_Leg_{x}",
        (0.12, 0.12, 0.76),
        (x, -0.17, 0.38),
        wood_dark,
    )

# Задние ножки продолжаются вверх и служат стойками спинки.
for x in (-0.94, 0.94):
    create_block(
        f"Bench_Back_Post_{x}",
        (0.12, 0.12, 1.56),
        (x, 0.17, 0.78),
        wood_dark,
    )

# Перекладины под сиденьем.
create_block("Bench_Front_Apron", (2.0, 0.08, 0.12), (0, -0.17, 0.67), wood_dark)
create_block("Bench_Back_Apron",  (2.0, 0.08, 0.12), (0,  0.17, 0.67), wood_dark)

for x in (-0.94, 0.94):
    create_block(
        f"Bench_Side_Apron_{x}",
        (0.08, 0.28, 0.12),
        (x, 0, 0.67),
        wood_dark,
    )

# Две горизонтальные доски спинки.
create_block("Bench_Backrest_Lower", (2.14, 0.10, 0.18), (0, 0.22, 1.12), wood)
create_block("Bench_Backrest_Upper", (2.14, 0.10, 0.18), (0, 0.22, 1.38), wood)