"""
Blender Operators and UI Panel for Ramp Generator
==================================================
Provides:
- RAMP_OT_select_vertices: Pick 4 vertices in edit mode
- RAMP_OT_generate: Generate ramp from selected vertices
- RAMP_PT_main_panel: UI panel in 3D Viewport sidebar
"""

import bpy
import bmesh
from bpy.props import (
    FloatProperty, IntProperty, BoolProperty, 
    EnumProperty, FloatVectorProperty
)
from bpy.types import Operator, Panel, PropertyGroup


class RampProperties(PropertyGroup):
    """User-configurable properties shown in the UI panel."""
    
    radius_top: FloatProperty(
        name="Radius oben (Straße)",
        description="Ausrundungsradius Anfahrt oben (Straßenseite)",
        default=20.0,
        min=1.0,
        max=100.0,
        unit='LENGTH',
        subtype='DISTANCE'
    )
    
    radius_bottom: FloatProperty(
        name="Radius unten (TG)",
        description="Ausrundungsradius Anfahrt unten (Tiefgarage)",
        default=15.0,
        min=1.0,
        max=100.0,
        unit='LENGTH',
        subtype='DISTANCE'
    )
    
    longitudinal_segments: IntProperty(
        name="Längs-Segmente",
        description="Auflösung entlang Rampenlänge",
        default=40,
        min=4,
        max=200
    )
    
    transverse_segments: IntProperty(
        name="Quer-Segmente",
        description="Auflösung quer zur Rampe",
        default=8,
        min=2,
        max=50
    )
    
    thickness: FloatProperty(
        name="Plattenstärke",
        description="Dicke der Rampenplatte",
        default=0.20,
        min=0.0,
        max=2.0,
        unit='LENGTH',
        subtype='DISTANCE'
    )
    
    max_gradient: FloatProperty(
        name="Max Gefälle (%)",
        description="Maximales zulässiges Längsgefälle",
        default=15.0,
        min=1.0,
        max=30.0,
        subtype='PERCENTAGE'
    )
    
    show_analysis: BoolProperty(
        name="Analyse anzeigen",
        description="Rampenanalyse nach Generierung anzeigen",
        default=True
    )
    
    apply_smooth: BoolProperty(
        name="Smooth Shading",
        description="Glattes Shading auf Rampe anwenden",
        default=True
    )


class RAMP_OT_generate(Operator):
    """Generate ramp from 4 selected vertices"""
    bl_idname = "ramp.generate"
    bl_label = "Rampe generieren"
    bl_description = "Generiert eine Rampe aus 4 ausgewählten Vertices mit Ausrundungen"
    bl_options = {'REGISTER', 'UNDO'}
    
    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return (obj is not None and 
                obj.type == 'MESH' and 
                context.mode == 'EDIT_MESH')
    
    def execute(self, context):
        from .ramp_math import (
            RampParameters, RampVertex, 
            generate_ramp_mesh, analyze_ramp
        )
        
        obj = context.active_object
        props = context.scene.ramp_props
        
        # Get selected vertices
        bm = bmesh.from_edit_mesh(obj.data)
        bm.verts.ensure_lookup_table()
        
        selected = [v for v in bm.verts if v.select]
        
        if len(selected) != 4:
            self.report({'ERROR'}, 
                f"Bitte genau 4 Vertices auswählen! (Aktuell: {len(selected)})")
            return {'CANCELLED'}
        
        # Convert to world space
        world_matrix = obj.matrix_world
        ramp_vertices = []
        for v in selected:
            world_co = world_matrix @ v.co
            ramp_vertices.append(
                RampVertex(world_co.x, world_co.y, world_co.z)
            )
        
        # Build parameters
        params = RampParameters(
            radius_top=props.radius_top,
            radius_bottom=props.radius_bottom,
            longitudinal_segments=props.longitudinal_segments,
            transverse_segments=props.transverse_segments,
            thickness=props.thickness,
            max_gradient=props.max_gradient,
        )
        
        # Analyze first
        analysis = analyze_ramp(ramp_vertices, params)
        
        # Show warnings
        for warning in analysis.warnings:
            self.report({'WARNING'}, warning)
        
        # Generate mesh
        verts, faces = generate_ramp_mesh(ramp_vertices, params)
        
        # Switch to object mode to create new object
        bpy.ops.object.mode_set(mode='OBJECT')
        
        # Create mesh and object
        mesh = bpy.data.meshes.new("Rampe")
        ramp_obj = bpy.data.objects.new("Rampe", mesh)
        
        # Link to collection
        context.collection.objects.link(ramp_obj)
        
        # Set mesh data
        mesh.from_pydata(verts, [], faces)
        mesh.update()
        
        # Smooth shading
        if props.apply_smooth:
            for poly in mesh.polygons:
                poly.use_smooth = True
        
        # Select the new object
        bpy.ops.object.select_all(action='DESELECT')
        ramp_obj.select_set(True)
        context.view_layer.objects.active = ramp_obj
        
        # Report analysis
        if props.show_analysis:
            self.report({'INFO'}, 
                f"✓ Rampe generiert: "
                f"Gefälle {analysis.gradient:.1f}%, "
                f"Länge {analysis.ramp_length:.1f}m, "
                f"Breite {analysis.ramp_width:.1f}m, "
                f"Höhendiff {analysis.height_difference:.2f}m"
            )
        
        return {'FINISHED'}


class RAMP_OT_generate_free(Operator):
    """Generate ramp from 4 manually entered coordinates"""
    bl_idname = "ramp.generate_free"
    bl_label = "Rampe aus Koordinaten"
    bl_description = "Generiert eine Rampe aus manuell eingegebenen Koordinaten"
    bl_options = {'REGISTER', 'UNDO'}
    
    # 4 vertex coordinates as properties
    v1: FloatVectorProperty(name="Punkt 1 (oben links)", size=3, default=(0, 0, 0))
    v2: FloatVectorProperty(name="Punkt 2 (oben rechts)", size=3, default=(6, 0, 0))
    v3: FloatVectorProperty(name="Punkt 3 (unten rechts)", size=3, default=(6, 20, -3))
    v4: FloatVectorProperty(name="Punkt 4 (unten links)", size=3, default=(0, 20, -3.2))
    
    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self, width=400)
    
    def draw(self, context):
        layout = self.layout
        layout.label(text="4 Eckpunkte der Rampe (X, Y, Z):")
        layout.separator()
        layout.prop(self, "v1")
        layout.prop(self, "v2")
        layout.prop(self, "v3")
        layout.prop(self, "v4")
    
    def execute(self, context):
        from .ramp_math import (
            RampParameters, RampVertex,
            generate_ramp_mesh, analyze_ramp
        )
        
        props = context.scene.ramp_props
        
        ramp_vertices = [
            RampVertex(self.v1[0], self.v1[1], self.v1[2]),
            RampVertex(self.v2[0], self.v2[1], self.v2[2]),
            RampVertex(self.v3[0], self.v3[1], self.v3[2]),
            RampVertex(self.v4[0], self.v4[1], self.v4[2]),
        ]
        
        params = RampParameters(
            radius_top=props.radius_top,
            radius_bottom=props.radius_bottom,
            longitudinal_segments=props.longitudinal_segments,
            transverse_segments=props.transverse_segments,
            thickness=props.thickness,
            max_gradient=props.max_gradient,
        )
        
        analysis = analyze_ramp(ramp_vertices, params)
        for warning in analysis.warnings:
            self.report({'WARNING'}, warning)
        
        verts, faces = generate_ramp_mesh(ramp_vertices, params)
        
        mesh = bpy.data.meshes.new("Rampe")
        ramp_obj = bpy.data.objects.new("Rampe", mesh)
        context.collection.objects.link(ramp_obj)
        
        mesh.from_pydata(verts, [], faces)
        mesh.update()
        
        if props.apply_smooth:
            for poly in mesh.polygons:
                poly.use_smooth = True
        
        bpy.ops.object.select_all(action='DESELECT')
        ramp_obj.select_set(True)
        context.view_layer.objects.active = ramp_obj
        
        self.report({'INFO'},
            f"✓ Rampe: {analysis.gradient:.1f}% Gefälle, "
            f"{analysis.ramp_length:.1f}m lang, "
            f"ΔH {analysis.height_difference:.2f}m"
        )
        
        return {'FINISHED'}


class RAMP_PT_main_panel(Panel):
    """Main panel in 3D Viewport sidebar"""
    bl_label = "Rampen Generator"
    bl_idname = "RAMP_PT_main_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Rampe"
    
    def draw(self, context):
        layout = self.layout
        props = context.scene.ramp_props
        
        # Header
        box = layout.box()
        box.label(text="🚗 Rampen Generator", icon='MESH_PLANE')
        
        # Generate buttons
        layout.separator()
        col = layout.column(align=True)
        col.scale_y = 1.5
        col.operator("ramp.generate", 
            text="⬆ Rampe aus 4 Vertices", icon='VERTEXSEL')
        col.separator()
        col.operator("ramp.generate_free",
            text="📐 Rampe aus Koordinaten", icon='EDITMODE_HLT')
        
        # Parameters
        layout.separator()
        box = layout.box()
        box.label(text="Ausrundungen:", icon='SMOOTHCURVE')
        box.prop(props, "radius_top")
        box.prop(props, "radius_bottom")
        
        layout.separator()
        box = layout.box()
        box.label(text="Mesh-Auflösung:", icon='MESH_GRID')
        box.prop(props, "longitudinal_segments")
        box.prop(props, "transverse_segments")
        
        layout.separator()
        box = layout.box()
        box.label(text="Konstruktion:", icon='MOD_BUILD')
        box.prop(props, "thickness")
        box.prop(props, "max_gradient")
        
        layout.separator()
        box = layout.box()
        box.label(text="Optionen:", icon='PREFERENCES')
        box.prop(props, "show_analysis")
        box.prop(props, "apply_smooth")


class RAMP_PT_help_panel(Panel):
    """Help panel with usage instructions"""
    bl_label = "Anleitung"
    bl_idname = "RAMP_PT_help_panel"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Rampe"
    bl_options = {'DEFAULT_CLOSED'}
    
    def draw(self, context):
        layout = self.layout
        
        box = layout.box()
        col = box.column(align=True)
        col.label(text="Methode 1: Vertex-Selektion")
        col.label(text="1. Mesh mit 4+ Vertices erstellen")
        col.label(text="2. Edit Mode → 4 Eckpunkte wählen")
        col.label(text="3. 'Rampe aus 4 Vertices' klicken")
        
        layout.separator()
        
        box = layout.box()
        col = box.column(align=True)
        col.label(text="Methode 2: Koordinaten")
        col.label(text="1. 'Rampe aus Koordinaten' klicken")
        col.label(text="2. 4 XYZ-Koordinaten eingeben")
        col.label(text="3. OK → Rampe wird generiert")
        
        layout.separator()
        
        box = layout.box()
        col = box.column(align=True)
        col.label(text="Richtlinien:")
        col.label(text="• Max Gefälle: 15% (Wohnen)")
        col.label(text="• Ausrundung oben: ≥ 20m")
        col.label(text="• Ausrundung unten: ≥ 15m")
        col.label(text="• Min Breite: 2.75m (einspurig)")
        col.label(text="• Max Querneigung: 2.5%")


# Registration lists
classes = (
    RampProperties,
    RAMP_OT_generate,
    RAMP_OT_generate_free,
    RAMP_PT_main_panel,
    RAMP_PT_help_panel,
)
