import bpy
import bpy_extras
import os
import json

# --------------------
# Basic configuration
# --------------------
OUTPUT_ROOT = r"C:\Users\texxm\Desktop\Thesis\Code\synthetic-data-generation-v1\output"
NUM_IMAGES = 1
TRAY_ROWS = 8
TRAY_COLS = 16
IMG_WIDTH = 1920
IMG_HEIGHT = 1080

# --------------------
# Helper functions
# --------------------
def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def ensure_dirs():
    os.makedirs(os.path.join(OUTPUT_ROOT, "rgb"), exist_ok=True)
    os.makedirs(os.path.join(OUTPUT_ROOT, "labels"), exist_ok=True)

def create_tray_and_seedlings():
    cells = []
    tray_width = 0.8
    tray_height = 0.4
    margin = 0.02
    usable_w = tray_width - 2 * margin
    usable_h = tray_height - 2 * margin
    dx = usable_w / TRAY_COLS
    dy = usable_h / TRAY_ROWS

    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0))
    tray = bpy.context.object
    tray.name = "Tray"

    # Create a dark tray material (Cycles/EEVEE)
    mat_tray = bpy.data.materials.new(name="TrayMat")
    mat_tray.use_nodes = True
    nodes = mat_tray.node_tree.nodes
    principled = nodes.get("Principled BSDF")
    principled.inputs["Base Color"].default_value = (0.05, 0.05, 0.05, 1.0)  # very dark gray
    principled.inputs["Roughness"].default_value = 0.4

    # Assign to tray
    tray.data.materials.clear()
    tray.data.materials.append(mat_tray)

    # Scale tray
    tray_width = 0.8
    tray_height = 0.4
    tray.scale.x = tray_width / 2
    tray.scale.y = tray_height / 2

    for r in range(TRAY_ROWS):
        for c in range(TRAY_COLS):
            x = -tray_width / 2 + margin + (c + 0.5) * dx
            y = -tray_height / 2 + margin + (r + 0.5) * dy
            z = 0.01

            bpy.ops.mesh.primitive_cylinder_add(
                radius=min(dx, dy) * 0.3,
                depth=0.02,
                location=(x, y, z)
            )
            soil = bpy.context.object
            soil.name = f"Soil_{r}_{c}"

            bpy.ops.mesh.primitive_cone_add(
                radius1=min(dx, dy) * 0.15,
                depth=0.05,
                location=(x, y, z + 0.04)
            )
            seedling = bpy.context.object
            seedling.name = f"Seedling_{r}_{c}"

            cells.append({
                "row": r,
                "col": c,
                "center": (x, y, z + 0.04),
                "object_name": seedling.name,
            })

    return tray, cells

def setup_camera_and_light():
    bpy.ops.object.camera_add(location=(0, 0, 1.5), rotation=(0, 0, 0))
    cam = bpy.context.object
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = 1.0
    bpy.context.scene.camera = cam

    bpy.ops.object.light_add(type='AREA', location=(0, 0, 1.5))
    light = bpy.context.object
    light.data.energy = 150
    light.rotation_euler = (0, 0, 0)

def setup_render():
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 64
    scene.render.resolution_x = IMG_WIDTH
    scene.render.resolution_y = IMG_HEIGHT
    scene.render.film_transparent = False
    scene.view_layers["ViewLayer"].use_pass_object_index = True

def render_rgb(index):
    scene = bpy.context.scene
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.image_settings.quality = 95
    scene.render.filepath = os.path.join(OUTPUT_ROOT, "rgb", f"seedling_{index:04d}.jpg")
    bpy.ops.render.render(write_still=True)

def assign_object_indices(cells):
    for i, cell in enumerate(cells, start=1):
        obj = bpy.data.objects[cell["object_name"]]
        obj.pass_index = i
        cell["index"] = i

def compute_bboxes(cells):
    scene = bpy.context.scene
    cam = scene.camera
    bboxes = []

    for cell in cells:
        obj = bpy.data.objects[cell["object_name"]]
        mesh = obj.to_mesh()
        mat_world = obj.matrix_world

        xs = []
        ys = []
        for v in mesh.vertices:
            co_world = mat_world @ v.co
            co_cam = bpy_extras.object_utils.world_to_camera_view(scene, cam, co_world)
            xs.append(co_cam.x)
            ys.append(co_cam.y)
        obj.to_mesh_clear()

        umin = max(0.0, min(xs))
        umax = min(1.0, max(xs))
        vmin = max(0.0, min(ys))
        vmax = min(1.0, max(ys))

        xmin = int(umin * IMG_WIDTH)
        xmax = int(umax * IMG_WIDTH)
        ymin = int((1.0 - vmax) * IMG_HEIGHT)
        ymax = int((1.0 - vmin) * IMG_HEIGHT)

        bboxes.append({
            "row": cell["row"],
            "col": cell["col"],
            "index": cell["index"],
            "bbox": [xmin, ymin, xmax, ymax],
            "seedling_count": 1,
        })

    return bboxes

def save_labels(index, bboxes):
    label_path = os.path.join(OUTPUT_ROOT, "labels", f"seedling_{index:04d}.json")
    with open(label_path, "w") as f:
        json.dump({"image_index": index, "bboxes": bboxes}, f, indent=2)

# --------------------
# Main
# --------------------
def main():
    clear_scene()
    ensure_dirs()
    setup_render()
    setup_camera_and_light()
    tray, cells = create_tray_and_seedlings()
    assign_object_indices(cells)

    for i in range(1, NUM_IMAGES + 1):
        render_rgb(i)
        bboxes = compute_bboxes(cells)
        save_labels(i, bboxes)

if __name__ == "__main__":
    main()
