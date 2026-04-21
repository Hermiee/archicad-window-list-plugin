"""
Ramp Generator - Blender Addon
===============================
Automatic ramp generation for architectural models.

Features:
- Pick 4 vertices or enter coordinates manually
- Vertical curves (Ausrundungen) at top and bottom
- Configurable radii, mesh resolution, slab thickness
- Guideline compliance checking (gradient, width, cross-slope)
- German UI for Austrian/German architects

Installation:
1. Blender → Edit → Preferences → Add-ons → Install
2. Select the .zip file of this addon
3. Enable "Mesh: Rampen Generator"
4. Find the panel in 3D Viewport → Sidebar (N) → "Rampe" tab
"""

bl_info = {
    "name": "Rampen Generator",
    "author": "Hermiee (github.com/Hermiee)",
    "version": (1, 0, 0),
    "blender": (3, 0, 0),
    "location": "View3D > Sidebar > Rampe",
    "description": "Generiert Rampen mit Ausrundungen aus 4 Eckpunkten",
    "category": "Mesh",
    "doc_url": "https://github.com/Hermiee/archicad-window-list-plugin",
    "tracker_url": "https://github.com/Hermiee/archicad-window-list-plugin/issues",
}

import bpy

from .operators import (
    RampProperties,
    RAMP_OT_generate,
    RAMP_OT_generate_free,
    RAMP_PT_main_panel,
    RAMP_PT_help_panel,
    classes,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.Scene.ramp_props = bpy.props.PointerProperty(type=RampProperties)
    print(f"[Rampen Generator] v{'.'.join(str(v) for v in bl_info['version'])} aktiviert")


def unregister():
    del bpy.types.Scene.ramp_props
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
    print("[Rampen Generator] deaktiviert")


if __name__ == "__main__":
    register()
