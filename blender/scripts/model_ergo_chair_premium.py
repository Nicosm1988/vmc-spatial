import bpy
import bmesh
import math
import os

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
PREVIEW_DIR = os.environ.get(
    "VMC_ASSET_PREVIEW_DIR",
    os.path.join(REPO_ROOT, "blender", "previews"),
)

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    for col in bpy.data.collections:
        bpy.data.collections.remove(col)
    for mat in bpy.data.materials:
        bpy.data.materials.remove(mat)

def setup_clay_material():
    mat = bpy.data.materials.new(name="Clay")
    try: mat.use_nodes = True
    except: pass
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs['Base Color'].default_value = (0.5, 0.5, 0.5, 1.0)
    bsdf.inputs['Metallic'].default_value = 0.0
    bsdf.inputs['Roughness'].default_value = 0.8
    return mat

def assign_material(obj, mat):
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)

def join_objects(objs, name):
    ctx = bpy.context
    bpy.ops.object.select_all(action='DESELECT')
    ctx.view_layer.objects.active = objs[0]
    for obj in objs:
        obj.select_set(True)
    bpy.ops.object.join()
    active = ctx.active_object
    active.name = name
    return active

def build_blockout(mat):
    # 1. Base & Casters
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.04, depth=0.1, location=(0, 0, 0.15))
    hub = bpy.context.active_object
    assign_material(hub, mat)
    
    for i in range(5):
        angle = (i / 5.0) * math.pi * 2
        
        # Spoke - straight flat profile
        bpy.ops.mesh.primitive_cube_add(size=1)
        spoke = bpy.context.active_object
        spoke.scale = (0.34, 0.025, 0.015)
        spoke.location = (0.17, 0, 0.12)
        bpy.ops.object.transform_apply(scale=True)
        
        # Taper
        bpy.ops.object.mode_set(mode='EDIT')
        bm = bmesh.from_edit_mesh(spoke.data)
        for v in bm.verts:
            if v.co.x > 0:
                v.co.y *= 0.6
                v.co.z *= 0.6
                v.co.z -= 0.04 
        bmesh.update_edit_mesh(spoke.data)
        bpy.ops.object.mode_set(mode='OBJECT')
        
        # Caster simple representation
        bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.025, depth=0.04, location=(0.32, 0, 0.025))
        caster = bpy.context.active_object
        caster.rotation_euler = (math.pi/2, 0, 0)
        
        leg = join_objects([spoke, caster], f"Leg_{i}")
        assign_material(leg, mat)
        
        # Rotate
        bpy.context.scene.cursor.location = (0,0,0)
        bpy.ops.object.select_all(action='DESELECT')
        leg.select_set(True)
        bpy.context.view_layer.objects.active = leg
        bpy.ops.object.origin_set(type='ORIGIN_CURSOR')
        leg.rotation_euler = (0, 0, angle)
    
    # 2. Gas Lift & Mechanism
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.02, depth=0.25, location=(0, 0, 0.3))
    gas = bpy.context.active_object
    assign_material(gas, mat)
    
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -0.02, 0.45))
    mech = bpy.context.active_object
    mech.scale = (0.16, 0.20, 0.05)
    assign_material(mech, mat)
    
    # 3. Seat
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -0.05, 0.50))
    seat = bpy.context.active_object
    seat.scale = (0.50, 0.48, 0.015)
    bpy.ops.object.transform_apply(scale=True)
    
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(seat.data)
    for v in bm.verts:
        # Strong waterfall front
        if v.co.y < -0.15:
            v.co.z -= ((abs(v.co.y) - 0.15)**1.5) * 0.8
        # Flatter bowl
        dist = math.sqrt(v.co.x**2 + v.co.y**2)
        if dist < 0.2:
            v.co.z -= 0.01
    bmesh.update_edit_mesh(seat.data)
    bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.shade_smooth()
    mod = seat.modifiers.new("Subsurf", 'SUBSURF')
    mod.levels = 2
    assign_material(seat, mat)
    
    # 4. Backrest Frame (More rectangular, less side curvature)
    curve_data = bpy.data.curves.new('Frame', type='CURVE')
    curve_data.dimensions = '3D'
    spline = curve_data.splines.new('BEZIER')
    
    w_top = 0.24
    w_mid = 0.22
    w_bot = 0.20
    h_top = 1.22
    h_bot = 0.52
    y_top = 0.32
    y_mid = 0.28
    y_bot = 0.22
    
    # Rectangular shape, straight sides
    pts = [
        (-w_bot, y_bot, h_bot), 
        (-w_mid, y_mid, (h_top+h_bot)/2), 
        (-w_top, y_top, h_top-0.05), # Top left curve
        (-w_top+0.05, y_top, h_top), # Top flat edge
        (w_top-0.05, y_top, h_top), # Top flat edge right
        (w_top, y_top, h_top-0.05), # Top right curve
        (w_mid, y_mid, (h_top+h_bot)/2), 
        (w_bot, y_bot, h_bot)
    ]
    
    spline.bezier_points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        spline.bezier_points[i].co = p
        spline.bezier_points[i].handle_left_type = 'AUTO'
        spline.bezier_points[i].handle_right_type = 'AUTO'
        
    spline.use_cyclic_u = True
    frame = bpy.data.objects.new('Backrest_Frame', curve_data)
    bpy.context.collection.objects.link(frame)
    curve_data.bevel_depth = 0.012
    assign_material(frame, mat)
    
    # Mesh plane proxy inside the frame
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, (y_top+y_bot)/2, (h_top+h_bot)/2))
    mesh = bpy.context.active_object
    mesh.scale = (w_top*1.8, h_top-h_bot-0.05, 1)
    mesh.rotation_euler = (math.pi/2 - 0.12, 0, 0)
    assign_material(mesh, mat)
    
    # 5. Y-Spine (Herman Miller Cosm style)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0.18, 0.55))
    spine = bpy.context.active_object
    spine.scale = (0.04, 0.03, 0.35)
    bpy.ops.object.transform_apply(scale=True)
    
    # Left branch towards frame
    bpy.ops.mesh.primitive_cube_add(size=1, location=(-0.08, 0.22, 0.78))
    l_branch = bpy.context.active_object
    l_branch.scale = (0.025, 0.02, 0.25)
    l_branch.rotation_euler = (0, -math.pi/5, 0)
    bpy.ops.object.transform_apply(scale=True)
    
    # Right branch
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.08, 0.22, 0.78))
    r_branch = bpy.context.active_object
    r_branch.scale = (0.025, 0.02, 0.25)
    r_branch.rotation_euler = (0, math.pi/5, 0)
    bpy.ops.object.transform_apply(scale=True)
    
    spine_full = join_objects([spine, l_branch, r_branch], "Y_Spine")
    mod = spine_full.modifiers.new("Subsurf", 'SUBSURF')
    mod.levels = 2
    assign_material(spine_full, mat)
    bpy.ops.object.shade_smooth()
    
    # 6. Armrests (Stems starting from mechanism center, angled out)
    for side in [-1, 1]:
        # Stem
        bpy.ops.mesh.primitive_cube_add(size=1, location=(side * 0.15, -0.05, 0.50))
        arm = bpy.context.active_object
        arm.scale = (0.015, 0.04, 0.20)
        bpy.ops.object.transform_apply(scale=True)
        
        bpy.ops.object.mode_set(mode='EDIT')
        bm = bmesh.from_edit_mesh(arm.data)
        for v in bm.verts:
            if v.co.z > 0: # top
                # angle outwards
                v.co.x += side * 0.12
            else:
                # bottom attaches to mech
                pass
        bmesh.update_edit_mesh(arm.data)
        bpy.ops.object.mode_set(mode='OBJECT')
        assign_material(arm, mat)
        
        # Pad (Flatter, wider)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(side * 0.27, -0.05, 0.60))
        pad = bpy.context.active_object
        pad.scale = (0.05, 0.12, 0.008)
        mod = pad.modifiers.new("Bevel", 'BEVEL')
        mod.width = 0.01
        assign_material(pad, mat)

def setup_studio():
    bpy.ops.mesh.primitive_plane_add(size=10, location=(0, 0, 0))
    backdrop = bpy.context.active_object
    
    cam_data = bpy.data.cameras.new("Camera")
    # Tweak lens to match perspective
    cam_data.lens = 45 
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj
    
    # Lights
    light_data = bpy.data.lights.new(name="Light", type='AREA')
    light_data.energy = 800
    light_data.size = 5
    light_obj = bpy.data.objects.new(name="Light", object_data=light_data)
    bpy.context.collection.objects.link(light_obj)
    light_obj.location = (2, -3, 3)
    
    import mathutils
    target = mathutils.Vector((0, 0, 0.6))
    direction = target - light_obj.location
    light_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    
    return cam_obj

def render_views(cam_obj):
    bpy.context.scene.render.engine = 'BLENDER_EEVEE_NEXT' if hasattr(bpy.types.Scene, 'eevee') else 'BLENDER_EEVEE'
    bpy.context.scene.render.resolution_x = 720
    bpy.context.scene.render.resolution_y = 1280
    
    out_dir = PREVIEW_DIR
    if not os.path.exists(out_dir): os.makedirs(out_dir)
    
    import mathutils
    target = mathutils.Vector((0, 0, 0.55))
    
    # Perspective to match photo (slightly right, slightly above, pointing down)
    cam_obj.location = (0.7, -1.8, 1.1)
    direction = target - mathutils.Vector(cam_obj.location)
    cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    
    bpy.context.scene.render.filepath = os.path.join(out_dir, "clay_photo_match.png")
    bpy.ops.render.render(write_still=True)
    
    # Ortho Front
    cam_data = cam_obj.data
    cam_data.type = 'ORTHO'
    cam_data.ortho_scale = 1.4
    cam_obj.location = (0, -2.5, 0.6)
    cam_obj.rotation_euler = (math.pi/2, 0, 0)
    bpy.context.scene.render.filepath = os.path.join(out_dir, "clay_ortho_front.png")
    bpy.ops.render.render(write_still=True)
    
    # Ortho Side
    cam_obj.location = (2.5, 0, 0.6)
    cam_obj.rotation_euler = (math.pi/2, 0, math.pi/2)
    bpy.context.scene.render.filepath = os.path.join(out_dir, "clay_ortho_side.png")
    bpy.ops.render.render(write_still=True)

if __name__ == "__main__":
    clear_scene()
    mat = setup_clay_material()
    build_blockout(mat)
    cam = setup_studio()
    render_views(cam)
