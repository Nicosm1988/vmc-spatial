import bpy
import bmesh
import math
import os

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
EXPORT_DIR = os.environ.get(
    "VMC_ASSET_EXPORT_DIR",
    os.path.join(REPO_ROOT, "blender", "exports"),
)

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for collection in bpy.data.collections:
        bpy.data.collections.remove(collection)

def export_glb(name):
    # Working exports are never promoted straight into the public runtime.
    # Promotion requires a completed manifest, audit and explicit approval.
    export_path = os.path.join(EXPORT_DIR, f"{name}.working.glb")
    os.makedirs(os.path.dirname(export_path), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=export_path,
        export_format='GLB',
        export_apply=True,
        export_normals=True,
        use_selection=False,
    )
    print(f"Working export (not runtime-approved): {export_path}")
    
def add_material(obj, mat_name):
    if mat_name not in bpy.data.materials:
        mat = bpy.data.materials.new(name=mat_name)
        mat.use_nodes = True
    else:
        mat = bpy.data.materials[mat_name]
    obj.data.materials.append(mat)
    return len(obj.data.materials) - 1

def build_desk():
    clear_scene()
    
    # Table Top
    bpy.ops.mesh.primitive_cube_add(size=1)
    top = bpy.context.active_object
    top.name = "TableTop"
    top.scale = (1.6, 0.8, 0.035)
    top.location = (0, 0, 0.74 - 0.0175)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    
    # Bevel top
    bpy.context.view_layer.objects.active = top
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.bevel(offset=0.005, segments=3, profile=0.5)
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.shade_smooth()
    
    add_material(top, "WoodLaminate")

    # Legs (O-shape)
    for x_pos in [-0.7, 0.7]:
        bpy.ops.mesh.primitive_cube_add(size=1)
        leg = bpy.context.active_object
        leg.name = f"Leg_{x_pos}"
        leg.scale = (0.05, 0.6, 0.7)
        leg.location = (x_pos, 0, 0.35)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        
        # Hollow out the leg to make an O frame
        bpy.context.view_layer.objects.active = leg
        bpy.ops.object.mode_set(mode='EDIT')
        bm = bmesh.from_edit_mesh(leg.data)
        for f in bm.faces:
            if abs(f.normal.x) > 0.9:
                f.select = True
            else:
                f.select = False
        bmesh.ops.inset_individual(bm, faces=[f for f in bm.faces if f.select], thickness=0.04)
        bmesh.ops.bridge_loops(bm, edges=bm.edges)
        bmesh.update_edit_mesh(leg.data)
        bpy.ops.object.mode_set(mode='OBJECT')
        
        bpy.ops.object.modifier_add(type='BEVEL')
        leg.modifiers["Bevel"].width = 0.003
        leg.modifiers["Bevel"].segments = 2
        bpy.ops.object.modifier_apply(modifier="Bevel")
        bpy.ops.object.shade_smooth()
        add_material(leg, "MetalPowder")

    export_glb("VMC_DESK_1600_01")

def build_chair():
    clear_scene()
    
    # Base casters/star
    bpy.ops.mesh.primitive_cylinder_add(radius=0.03, depth=0.2)
    center = bpy.context.active_object
    center.location = (0, 0, 0.1)
    
    for i in range(5):
        angle = i * (2 * math.pi / 5)
        bpy.ops.mesh.primitive_cube_add(size=1)
        arm = bpy.context.active_object
        arm.scale = (0.3, 0.03, 0.03)
        arm.location = (math.cos(angle)*0.15, math.sin(angle)*0.15, 0.05)
        arm.rotation_euler = (0, 0, angle)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        add_material(arm, "PlasticDark")
        
        # wheel
        bpy.ops.mesh.primitive_cylinder_add(radius=0.025, depth=0.04)
        wheel = bpy.context.active_object
        wheel.rotation_euler = (math.pi/2, 0, angle)
        wheel.location = (math.cos(angle)*0.3, math.sin(angle)*0.3, 0.025)
        add_material(wheel, "PlasticDark")
        
    add_material(center, "MetalChrome")
    
    # Seat
    bpy.ops.mesh.primitive_cube_add(size=1)
    seat = bpy.context.active_object
    seat.scale = (0.5, 0.5, 0.08)
    seat.location = (0, 0, 0.45)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    
    bpy.context.view_layer.objects.active = seat
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.bevel(offset=0.03, segments=4, profile=0.5)
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.shade_smooth()
    add_material(seat, "FabricSeat")
    
    # Backrest
    bpy.ops.mesh.primitive_cube_add(size=1)
    back = bpy.context.active_object
    back.scale = (0.45, 0.04, 0.6)
    back.location = (0, -0.22, 0.8)
    back.rotation_euler = (0.1, 0, 0)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    
    bpy.context.view_layer.objects.active = back
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.bevel(offset=0.02, segments=3)
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.shade_smooth()
    add_material(back, "MeshBack")
    
    export_glb("VMC_CHAIR_ERGO_01")

def build_monitor():
    clear_scene()
    
    # Screen body
    bpy.ops.mesh.primitive_cube_add(size=1)
    mon = bpy.context.active_object
    mon.scale = (0.8, 0.05, 0.34)
    mon.location = (0, 0, 0.45)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    
    # Curve it via SimpleDeform
    bpy.ops.object.modifier_add(type='SIMPLE_DEFORM')
    mon.modifiers["SimpleDeform"].deform_method = 'BEND'
    mon.modifiers["SimpleDeform"].angle = 0.2
    mon.modifiers["SimpleDeform"].deform_axis = 'Z'
    bpy.ops.object.modifier_apply(modifier="SimpleDeform")
    
    bpy.context.view_layer.objects.active = mon
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.bevel(offset=0.005, segments=2)
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.shade_smooth()
    
    # Separate material for the front face
    mat_plastic = add_material(mon, "PlasticDark")
    mat_screen = add_material(mon, "ScreenEmissive")
    
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(mon.data)
    for f in bm.faces:
        if f.normal.y < -0.9:
            f.material_index = mat_screen
        else:
            f.material_index = mat_plastic
    bmesh.update_edit_mesh(mon.data)
    bpy.ops.object.mode_set(mode='OBJECT')
    
    # Stand
    bpy.ops.mesh.primitive_cube_add(size=1)
    stand = bpy.context.active_object
    stand.scale = (0.2, 0.15, 0.02)
    stand.location = (0, 0.05, 0.01)
    add_material(stand, "MetalDark")
    
    bpy.ops.mesh.primitive_cylinder_add(radius=0.02, depth=0.3)
    pillar = bpy.context.active_object
    pillar.location = (0, 0.05, 0.15)
    add_material(pillar, "MetalDark")

    export_glb("VMC_MONITOR_34_01")

def build_linear_light():
    clear_scene()
    
    # Body
    bpy.ops.mesh.primitive_cube_add(size=1)
    body = bpy.context.active_object
    body.scale = (1.2, 0.05, 0.04)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    
    mat_body = add_material(body, "MetalWhite")
    mat_light = add_material(body, "LightEmissive")
    
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(body.data)
    for f in bm.faces:
        if f.normal.z < -0.9:
            f.material_index = mat_light
        else:
            f.material_index = mat_body
    bmesh.update_edit_mesh(body.data)
    bpy.ops.object.mode_set(mode='OBJECT')
    
    # Suspensions
    for x in [-0.5, 0.5]:
        bpy.ops.mesh.primitive_cylinder_add(radius=0.001, depth=0.5)
        cable = bpy.context.active_object
        cable.location = (x, 0, 0.25)
        add_material(cable, "MetalWhite")

    export_glb("VMC_LINEAR_LIGHT_01")

def build_videowall():
    clear_scene()
    
    # 55 inch module (1.21 x 0.68)
    bpy.ops.mesh.primitive_cube_add(size=1)
    vw = bpy.context.active_object
    vw.scale = (1.21, 0.08, 0.68)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    
    bpy.context.view_layer.objects.active = vw
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.bevel(offset=0.002, segments=2)
    bpy.ops.object.mode_set(mode='OBJECT')
    
    mat_frame = add_material(vw, "MetalBlack")
    mat_screen = add_material(vw, "ScreenEmissive")
    
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(vw.data)
    for f in bm.faces:
        # Screen is on +Z locally if rotated, let's assume +Y is front
        if f.normal.y < -0.9:
            f.material_index = mat_screen
        else:
            f.material_index = mat_frame
    bmesh.update_edit_mesh(vw.data)
    bpy.ops.object.mode_set(mode='OBJECT')

    export_glb("VMC_VIDEOWALL_MODULE_01")

if __name__ == "__main__":
    build_desk()
    build_chair()
    build_monitor()
    build_linear_light()
    build_videowall()
