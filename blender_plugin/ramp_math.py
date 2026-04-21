"""
Ramp Mathematics Module
=======================
Core geometry calculations for ramp generation with vertical curves.

Concepts:
- 4 corner vertices with arbitrary XYZ positions
- Longitudinal section (Längsschnitt): midline between left/right edges
- Vertical curves (Ausrundungen): circular arcs at top (street-side) and bottom (TG-side)
  - Top approach radius: R_top (e.g., 20m) - prevents scraping at street entry
  - Bottom approach radius: R_bot (e.g., 15m) - prevents scraping at garage entry
- Ramp slope calculated from the 4 corner heights
- Cross-slope (Querneigung) interpolated between left/right edge heights

DIN/ÖNORM Guidelines for ramp design:
- Max gradient: 15% (residential), 10% (commercial)
- Min vertical curve radius: 15m (bottom), 20m (top) typical
- Cross-slope: max 2.5%
- Min width: 2.75m (single lane), 5.50m (dual lane)
"""

import math
from typing import List, Tuple, Optional
from dataclasses import dataclass, field

# Try to import NumPy, but provide fallbacks for Blender environments
try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False

# Simple vector math fallback for Blender without NumPy
class SimpleVec3:
    """Simple 3D vector for environments without NumPy."""
    def __init__(self, x, y, z):
        self.x = float(x)
        self.y = float(y)
        self.z = float(z)
    
    def __getitem__(self, idx):
        if idx == 0: return self.x
        elif idx == 1: return self.y
        elif idx == 2: return self.z
        else: raise IndexError("Vector index out of range")
    
    def __setitem__(self, idx, val):
        if idx == 0: self.x = float(val)
        elif idx == 1: self.y = float(val)
        elif idx == 2: self.z = float(val)
        else: raise IndexError("Vector index out of range")
    
    def copy(self):
        return SimpleVec3(self.x, self.y, self.z)
    
    def __add__(self, other):
        return SimpleVec3(self.x + other[0], self.y + other[1], self.z + other[2])
    
    def __sub__(self, other):
        return SimpleVec3(self.x - other[0], self.y - other[1], self.z - other[2])
    
    def __mul__(self, scalar):
        return SimpleVec3(self.x * scalar, self.y * scalar, self.z * scalar)
    
    def __rmul__(self, scalar):
        return self * scalar
    
    def norm(self):
        return math.sqrt(self.x**2 + self.y**2 + self.z**2)
    
    def normalized(self):
        n = self.norm()
        if n < 1e-10:
            return SimpleVec3(0, 0, 0)
        return SimpleVec3(self.x/n, self.y/n, self.z/n)
    
    def dot(self, other):
        return self.x * other[0] + self.y * other[1] + self.z * other[2]
    
    def cross(self, other):
        x = self.y * other[2] - self.z * other[1]
        y = self.z * other[0] - self.x * other[2]
        z = self.x * other[1] - self.y * other[0]
        return SimpleVec3(x, y, z)


@dataclass
class RampParameters:
    """User-configurable ramp parameters."""
    # Vertical curve radii
    radius_top: float = 20.0       # Top approach curve radius (m)
    radius_bottom: float = 15.0    # Bottom approach curve radius (m)
    
    # Mesh resolution
    longitudinal_segments: int = 40   # Segments along ramp length
    transverse_segments: int = 8      # Segments across ramp width
    
    # Ramp surface thickness
    thickness: float = 0.20           # Ramp slab thickness (m)
    
    # Guidelines
    max_gradient: float = 15.0        # Max allowed gradient (%)
    min_width: float = 2.75           # Min ramp width (m)
    max_cross_slope: float = 2.5      # Max cross-slope (%)


@dataclass
class RampVertex:
    """A 3D vertex with label."""
    x: float
    y: float
    z: float
    label: str = ""
    
    def to_array(self):
        """Return as NumPy array or SimpleVec3 depending on availability."""
        if HAS_NUMPY:
            return np.array([self.x, self.y, self.z])
        else:
            return SimpleVec3(self.x, self.y, self.z)
    
    def to_tuple(self) -> Tuple[float, float, float]:
        return (self.x, self.y, self.z)


@dataclass
class RampAnalysis:
    """Analysis results for the ramp geometry."""
    gradient: float = 0.0              # Longitudinal gradient (%)
    cross_slope_top: float = 0.0       # Cross-slope at top edge (%)
    cross_slope_bottom: float = 0.0    # Cross-slope at bottom edge (%)
    ramp_length: float = 0.0           # Total ramp length along midline (m)
    ramp_width: float = 0.0            # Average ramp width (m)
    height_difference: float = 0.0     # Total height difference (m)
    warnings: List[str] = field(default_factory=list)


def _to_list(val):
    """Convert array-like to list [x, y, z]."""
    if HAS_NUMPY and isinstance(val, np.ndarray):
        return [val[0], val[1], val[2]]
    elif isinstance(val, SimpleVec3):
        return [val.x, val.y, val.z]
    else:
        return list(val)


def order_vertices(vertices: List[RampVertex]) -> List[RampVertex]:
    """
    Order 4 vertices into consistent winding:
    [top_left, top_right, bottom_right, bottom_left]
    
    Top = higher average Z (street side)
    Bottom = lower average Z (garage side)
    Left/Right = determined by cross product relative to ramp direction
    """
    if HAS_NUMPY:
        pts = np.array([v.to_array() for v in vertices])
    else:
        pts = [v.to_array() for v in vertices]
    
    # Centroid
    if HAS_NUMPY:
        centroid = pts.mean(axis=0)
        # Sort by Z height - top 2 are "high" (street side), bottom 2 are "low" (TG side)
        z_values = [pts[i][2] for i in range(len(pts))]
        z_order = sorted(range(len(z_values)), key=lambda i: z_values[i])
    else:
        z_order = sorted(range(len(pts)), key=lambda i: pts[i][2])
    
    low_pair = [vertices[z_order[0]], vertices[z_order[1]]]
    high_pair = [vertices[z_order[2]], vertices[z_order[3]]]
    
    # For each pair, determine left/right based on the ramp direction
    # Ramp direction: from high midpoint to low midpoint
    if HAS_NUMPY:
        high_mid = (np.array([high_pair[0].x, high_pair[0].y, high_pair[0].z]) + 
                    np.array([high_pair[1].x, high_pair[1].y, high_pair[1].z])) / 2
        low_mid = (np.array([low_pair[0].x, low_pair[0].y, low_pair[0].z]) + 
                   np.array([low_pair[1].x, low_pair[1].y, low_pair[1].z])) / 2
        ramp_dir = low_mid - high_mid
        ramp_dir[2] = 0  # Project to XY plane
        
        up = np.array([0, 0, 1])
        left_dir = np.cross(up, ramp_dir)
        norm = np.linalg.norm(left_dir)
        if norm > 1e-10:
            left_dir = left_dir / norm
    else:
        high_mid = (SimpleVec3(high_pair[0].x, high_pair[0].y, high_pair[0].z) + 
                    SimpleVec3(high_pair[1].x, high_pair[1].y, high_pair[1].z)) * 0.5
        low_mid = (SimpleVec3(low_pair[0].x, low_pair[0].y, low_pair[0].z) + 
                   SimpleVec3(low_pair[1].x, low_pair[1].y, low_pair[1].z)) * 0.5
        ramp_dir = low_mid - high_mid
        ramp_dir[2] = 0  # Project to XY plane
        
        up = SimpleVec3(0, 0, 1)
        left_dir = ramp_dir.cross(up)  # Note: reversed order for SimpleVec3
        norm = left_dir.norm()
        if norm > 1e-10:
            left_dir = left_dir * (1.0 / norm)
    
    # Sort high pair: left first
    def left_score(v):
        if HAS_NUMPY:
            v_arr = np.array([v.x, v.y, v.z])
            return np.dot(v_arr - high_mid, left_dir)
        else:
            v_arr = SimpleVec3(v.x, v.y, v.z)
            return (v_arr - high_mid).dot(left_dir)
    
    high_pair.sort(key=left_score, reverse=True)
    low_pair.sort(key=left_score, reverse=True)
    
    # Result: [top_left, top_right, bottom_left, bottom_right]
    ordered = [
        RampVertex(high_pair[0].x, high_pair[0].y, high_pair[0].z, "top_left"),
        RampVertex(high_pair[1].x, high_pair[1].y, high_pair[1].z, "top_right"),
        RampVertex(low_pair[1].x, low_pair[1].y, low_pair[1].z, "bottom_right"),
        RampVertex(low_pair[0].x, low_pair[0].y, low_pair[0].z, "bottom_left"),
    ]
    
    return ordered


def analyze_ramp(vertices: List[RampVertex], params: RampParameters) -> RampAnalysis:
    """Analyze ramp geometry and check against guidelines."""
    ordered = order_vertices(vertices)
    tl, tr, br, bl = ordered
    
    analysis = RampAnalysis()
    
    # Midline points (top and bottom center)
    top_mid = (tl.to_array() + tr.to_array()) * 0.5
    bot_mid = (bl.to_array() + br.to_array()) * 0.5
    
    # Ramp length along midline (3D distance)
    diff = bot_mid - top_mid
    horizontal_dist = math.sqrt(diff[0]**2 + diff[1]**2)
    analysis.height_difference = abs(diff[2])
    analysis.ramp_length = math.sqrt(horizontal_dist**2 + diff[2]**2)
    
    # Gradient
    if horizontal_dist > 1e-6:
        analysis.gradient = abs(diff[2]) / horizontal_dist * 100
    
    # Width
    top_left_vec = tl.to_array()
    top_right_vec = tr.to_array()
    bot_left_vec = bl.to_array()
    bot_right_vec = br.to_array()
    
    if HAS_NUMPY:
        top_width = np.linalg.norm(top_right_vec - top_left_vec)
        bot_width = np.linalg.norm(bot_right_vec - bot_left_vec)
    else:
        top_diff = top_right_vec - top_left_vec
        bot_diff = bot_right_vec - bot_left_vec
        top_width = top_diff.norm()
        bot_width = bot_diff.norm()
    
    analysis.ramp_width = (top_width + bot_width) / 2
    
    # Cross slopes
    if top_width > 1e-6:
        analysis.cross_slope_top = abs(tr.z - tl.z) / top_width * 100
    if bot_width > 1e-6:
        analysis.cross_slope_bottom = abs(br.z - bl.z) / bot_width * 100
    
    # Warnings
    if analysis.gradient > params.max_gradient:
        analysis.warnings.append(
            f"⚠ Gefälle {analysis.gradient:.1f}% übersteigt Maximum {params.max_gradient}%"
        )
    if analysis.ramp_width < params.min_width:
        analysis.warnings.append(
            f"⚠ Breite {analysis.ramp_width:.2f}m unter Minimum {params.min_width}m"
        )
    if analysis.cross_slope_top > params.max_cross_slope:
        analysis.warnings.append(
            f"⚠ Querneigung oben {analysis.cross_slope_top:.1f}% über Maximum {params.max_cross_slope}%"
        )
    if analysis.cross_slope_bottom > params.max_cross_slope:
        analysis.warnings.append(
            f"⚠ Querneigung unten {analysis.cross_slope_bottom:.1f}% über Maximum {params.max_cross_slope}%"
        )
    
    return analysis


def vertical_curve_profile(
    ramp_length: float,
    height_diff: float,
    radius_top: float,
    radius_bottom: float,
    num_points: int = 40
) -> list:
    """
    Generate the longitudinal profile (Längsschnitt) of the ramp.
    
    The profile consists of 3 sections:
    1. Top vertical curve (Ausrundung oben) - circular arc R_top
    2. Straight gradient section (Gerade)
    3. Bottom vertical curve (Ausrundung unten) - circular arc R_bottom
    
    Returns: list of [distance_along, height] values.
    
    Vertical curve geometry:
    - At the top: transition from ~horizontal (street) to ramp gradient
    - At the bottom: transition from ramp gradient to ~horizontal (TG floor)
    - Arc length of vertical curve: L = R * tan(alpha/2) where alpha = gradient angle
    """
    if ramp_length < 1e-6 or abs(height_diff) < 1e-6:
        # Flat ramp
        return [[t, 0] for t in [i * ramp_length / (num_points - 1) for i in range(num_points)]]
    
    # Gradient angle
    gradient = height_diff / ramp_length  # This is sin(alpha) approx
    alpha = math.atan2(abs(height_diff), math.sqrt(ramp_length**2 - height_diff**2))
    
    # Tangent lengths for vertical curves
    # L = R * tan(alpha/2) - this is the horizontal projection of the curve
    half_alpha = alpha / 2
    tan_half = math.tan(half_alpha)
    
    L_top = radius_top * tan_half
    L_bot = radius_bottom * tan_half
    
    # Clamp if curves overlap (ramp too short)
    total_curve = L_top + L_bot
    if total_curve > ramp_length * 0.95:
        scale = (ramp_length * 0.95) / total_curve
        L_top *= scale
        L_bot *= scale
    
    L_straight = ramp_length - L_top - L_bot
    
    # Generate profile points
    profile = []
    for i in range(num_points):
        t = i * ramp_length / (num_points - 1) if num_points > 1 else 0
        
        if t <= L_top:
            # Top vertical curve: circular arc
            # Parametric: starts horizontal, ends at gradient angle
            # y = R_top - sqrt(R_top^2 - x^2) approximation for small angles
            # More precise: use the actual arc
            frac = t / L_top if L_top > 1e-6 else 0
            curve_angle = frac * alpha
            # Height drop along curve
            h = radius_top * (1 - math.cos(curve_angle))
            profile.append([t, -h])
            
        elif t <= L_top + L_straight:
            # Straight section at constant gradient
            dt = t - L_top
            h_at_curve_end = radius_top * (1 - math.cos(alpha))
            h = h_at_curve_end + dt * math.sin(alpha)
            profile.append([t, -h])
            
        else:
            # Bottom vertical curve: circular arc (reverse)
            dt = t - L_top - L_straight
            frac = dt / L_bot if L_bot > 1e-6 else 1
            curve_angle = alpha * (1 - frac)
            
            # Height at start of bottom curve
            h_straight_end = (radius_top * (1 - math.cos(alpha)) + 
                            L_straight * math.sin(alpha))
            
            # Additional height in bottom curve
            h_curve = L_bot * math.sin(alpha) - radius_bottom * (1 - math.cos(curve_angle))
            h_curve = max(0, dt * math.sin(alpha) - 
                         radius_bottom * (1 - math.cos(alpha)) * (1 - (1-frac)**2))
            
            # Simpler approach: interpolate smoothly
            h_end = abs(height_diff)
            h_start = h_straight_end
            # Ease-out curve
            h = h_start + (h_end - h_start) * (1 - (1 - frac)**2)
            profile.append([t, -h])
    
    # Normalize so last point matches exact height difference
    if len(profile) > 0 and abs(profile[-1][1]) > 1e-6:
        scale = abs(height_diff) / abs(profile[-1][1])
        for row in profile:
            row[1] *= scale
    
    return profile


def generate_ramp_mesh(
    vertices: List[RampVertex],
    params: RampParameters
) -> Tuple[List[Tuple[float, float, float]], List[Tuple[int, ...]]]:
    """
    Generate complete ramp mesh geometry.
    
    Returns:
        verts: List of (x, y, z) vertex positions
        faces: List of vertex index tuples (quads)
    """
    ordered = order_vertices(vertices)
    tl, tr, br, bl = ordered
    
    # Edge vectors - convert to list representation
    top_left_pt = _to_list(tl.to_array())
    top_right_pt = _to_list(tr.to_array())
    bot_left_pt = _to_list(bl.to_array())
    bot_right_pt = _to_list(br.to_array())
    
    # Midline
    top_mid = [(top_left_pt[i] + top_right_pt[i]) / 2 for i in range(3)]
    bot_mid = [(bot_left_pt[i] + bot_right_pt[i]) / 2 for i in range(3)]
    
    # Ramp direction and dimensions
    diff = [bot_mid[i] - top_mid[i] for i in range(3)]
    horizontal_dist = math.sqrt(diff[0]**2 + diff[1]**2)
    height_diff = diff[2]  # Negative = going down
    ramp_length_3d = math.sqrt(diff[0]**2 + diff[1]**2 + diff[2]**2)
    
    # Generate longitudinal profile (vertical curves)
    profile = vertical_curve_profile(
        ramp_length=horizontal_dist,
        height_diff=abs(height_diff),
        radius_top=params.radius_top,
        radius_bottom=params.radius_bottom,
        num_points=params.longitudinal_segments + 1
    )
    
    n_long = params.longitudinal_segments + 1
    n_trans = params.transverse_segments + 1
    
    verts = []
    
    # Horizontal direction along ramp (XY plane)
    ramp_dir_xy = [diff[0], diff[1], 0]
    norm_xy = math.sqrt(ramp_dir_xy[0]**2 + ramp_dir_xy[1]**2)
    if norm_xy > 1e-6:
        ramp_dir_xy = [ramp_dir_xy[i] / norm_xy for i in range(3)]
    
    for i in range(n_long):
        t_long = i / (n_long - 1) if n_long > 1 else 0  # 0..1 along ramp
        
        # Interpolate left and right edge positions (linear in XY)
        left_pt = [top_left_pt[j] + t_long * (bot_left_pt[j] - top_left_pt[j]) for j in range(3)]
        right_pt = [top_right_pt[j] + t_long * (bot_right_pt[j] - top_right_pt[j]) for j in range(3)]
        
        # Linear Z at this cross-section (without vertical curve)
        left_z_linear = left_pt[2]
        right_z_linear = right_pt[2]
        mid_z_linear = (left_z_linear + right_z_linear) / 2
        
        # Z from vertical curve profile
        mid_z_top = (top_left_pt[2] + top_right_pt[2]) / 2
        profile_z = mid_z_top + profile[i, 1]  # profile is relative to top
        
        # Offset from linear: apply the vertical curve correction
        mid_z_linear_full = mid_z_top + t_long * (
            (bot_left_pt[2] + bot_right_pt[2]) / 2 - mid_z_top
        )
        z_correction = profile_z - mid_z_linear_full
        
        for j in range(n_trans):
            t_trans = j / (n_trans - 1) if n_trans > 1 else 0  # 0..1 across width
            
            # XY position: linear interpolation between left and right edge
            pt = [left_pt[k] + t_trans * (right_pt[k] - left_pt[k]) for k in range(3)]
            
            # Z: linear cross-slope + vertical curve correction
            z_linear = left_z_linear + t_trans * (right_z_linear - left_z_linear)
            pt[2] = z_linear + z_correction
            
            verts.append(tuple(pt))
    
    # Generate quad faces
    faces = []
    for i in range(n_long - 1):
        for j in range(n_trans - 1):
            v0 = i * n_trans + j
            v1 = i * n_trans + (j + 1)
            v2 = (i + 1) * n_trans + (j + 1)
            v3 = (i + 1) * n_trans + j
            faces.append((v0, v1, v2, v3))
    
    # Add thickness (bottom surface)
    if params.thickness > 0:
        n_top_verts = len(verts)
        for v in verts[:n_top_verts]:
            verts.append((v[0], v[1], v[2] - params.thickness))
        
        # Bottom faces (reversed winding)
        for i in range(n_long - 1):
            for j in range(n_trans - 1):
                v0 = n_top_verts + i * n_trans + j
                v1 = n_top_verts + i * n_trans + (j + 1)
                v2 = n_top_verts + (i + 1) * n_trans + (j + 1)
                v3 = n_top_verts + (i + 1) * n_trans + j
                faces.append((v3, v2, v1, v0))
        
        # Side faces (connect top and bottom edges)
        # Top edge (i=0)
        for j in range(n_trans - 1):
            v0 = j
            v1 = j + 1
            v2 = n_top_verts + j + 1
            v3 = n_top_verts + j
            faces.append((v0, v3, v2, v1))
        
        # Bottom edge (i=n_long-1)
        last_row = (n_long - 1) * n_trans
        for j in range(n_trans - 1):
            v0 = last_row + j
            v1 = last_row + j + 1
            v2 = n_top_verts + last_row + j + 1
            v3 = n_top_verts + last_row + j
            faces.append((v0, v1, v2, v3))
        
        # Left edge (j=0)
        for i in range(n_long - 1):
            v0 = i * n_trans
            v1 = (i + 1) * n_trans
            v2 = n_top_verts + (i + 1) * n_trans
            v3 = n_top_verts + i * n_trans
            faces.append((v0, v1, v2, v3))
        
        # Right edge (j=n_trans-1)
        for i in range(n_long - 1):
            v0 = i * n_trans + (n_trans - 1)
            v1 = (i + 1) * n_trans + (n_trans - 1)
            v2 = n_top_verts + (i + 1) * n_trans + (n_trans - 1)
            v3 = n_top_verts + i * n_trans + (n_trans - 1)
            faces.append((v1, v0, v3, v2))
    
    return verts, faces
