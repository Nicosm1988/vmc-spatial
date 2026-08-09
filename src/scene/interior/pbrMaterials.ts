/**
 * Centralized PBR material constants for the interior renderer.
 *
 * Source: provisional visual orientation from restricted evidence photographs (F-036/F-037
 * in ASSUMPTIONS_AND_FACTS.md, decision D-024). The photos were observed offline
 * to derive plausible color, roughness and metalness values. No photograph was
 * loaded, converted, or embedded as a texture. All values are procedural
 * constants and remain DEMO / NO VERIFICADOS.
 *
 * @see ASSET_POLICY.md § "Referencia visual para calibración PBR"
 */

// ---------------------------------------------------------------------------
// Provisional palette – visually oriented by restricted photos, not measured
// ---------------------------------------------------------------------------

/** Modular carpet tile – warm grey with subtle beige undertone. */
export const CARPET_COLOR = '#a9a39b'
export const CARPET_DARK_COLOR = '#8e8983'
export const CARPET_ROUGHNESS = 0.9
export const CARPET_METALNESS = 0.0

/** Desk / table top – white bone matte laminate. */
export const DESK_COLOR = '#ddd9d1'
export const DESK_ROUGHNESS = 0.54
export const DESK_METALNESS = 0.0
export const DESK_CLEARCOAT = 0.08
export const DESK_CLEARCOAT_ROUGHNESS = 0.56

/** Pedestal / drawer unit – warm white satin finish. */
export const PEDESTAL_COLOR = '#d6d3cc'
export const PEDESTAL_ROUGHNESS = 0.56
export const PEDESTAL_METALNESS = 0.0
export const PEDESTAL_CLEARCOAT = 0.06
export const PEDESTAL_CLEARCOAT_ROUGHNESS = 0.6

/** Ergonomic chair – mesh back, black. */
export const CHAIR_MESH_COLOR = '#202328'
export const CHAIR_MESH_ROUGHNESS = 0.9
export const CHAIR_MESH_METALNESS = 0.0

/** Chair base / stem – dark metallic. */
export const CHAIR_BASE_COLOR = '#14181c'
export const CHAIR_BASE_ROUGHNESS = 0.64
export const CHAIR_BASE_METALNESS = 0.05

/** Chair seat – dark charcoal fabric. */
export const CHAIR_SEAT_COLOR = '#171a1f'
export const CHAIR_SEAT_ROUGHNESS = 0.88
export const CHAIR_SEAT_METALNESS = 0.0

/** Chair armrests – dark polymer. */
export const CHAIR_ARMREST_COLOR = '#14181c'
export const CHAIR_ARMREST_ROUGHNESS = 0.58
export const CHAIR_ARMREST_METALNESS = 0.0

/** Videowall support panel – bronze/brown dark with decorative perforations. */
export const VIDEOWALL_PANEL_COLOR = '#6b5a4a'
export const VIDEOWALL_PANEL_ROUGHNESS = 0.45
export const VIDEOWALL_PANEL_METALNESS = 0.0

/** Divider panels – yellow/olive tone. */
export const DIVIDER_YELLOW_COLOR = '#aaa06b'
export const DIVIDER_GREEN_COLOR = '#78836d'
export const DIVIDER_ROUGHNESS = 0.84
export const DIVIDER_METALNESS = 0.0

/** Wall cladding – warm oak wood. */
export const WALL_WOOD_COLOR = '#b08050'
export const WALL_WOOD_ROUGHNESS = 0.6
export const WALL_WOOD_METALNESS = 0.0

/** Ceiling acoustic tile – off-white. */
export const CEILING_COLOR = '#d2d0ca'
export const CEILING_ROUGHNESS = 0.96
export const CEILING_METALNESS = 0.0
/** Recess behind the suspended tiles; supplies readable grid contrast. */
export const CEILING_RECESS_DAY = '#b4b5b2'
export const CEILING_RECESS_NIGHT = '#62666a'

/** Monitor frame – matte black plastic. */
export const MONITOR_FRAME_COLOR = '#07090c'
export const MONITOR_FRAME_ROUGHNESS = 0.28
export const MONITOR_FRAME_METALNESS = 0.0

/** Monitor stem/base – polished metal. */
export const MONITOR_STAND_COLOR = '#252a30'
export const MONITOR_STAND_ROUGHNESS = 0.22
export const MONITOR_STAND_METALNESS = 0.72

/** Concrete column – exposed aggregate, warm grey beige. */
export const CONCRETE_COLOR = '#a09890'
export const CONCRETE_ROUGHNESS = 0.88
export const CONCRETE_METALNESS = 0.0

/** Core walls – very dark blue-black. */
export const CORE_COLOR = '#0c1226'
export const CORE_ROUGHNESS = 0.82
export const CORE_METALNESS = 0.0

/** Window frame / mullion – aluminium. */
export const WINDOW_FRAME_COLOR = '#b0b4b8'
export const WINDOW_FRAME_ROUGHNESS = 0.3
export const WINDOW_FRAME_METALNESS = 0.74

/** Floor-to-ceiling glass – low-e coating. */
export const GLASS_COLOR = '#e7eef1'
export const GLASS_ROUGHNESS = 0.12
export const GLASS_METALNESS = 0.0
export const GLASS_TRANSMISSION = 0.92
export const GLASS_IOR = 1.5

/** Roller shade cassette – powder-coated aluminium. */
export const SHADE_CASSETTE_COLOR = '#c8c4be'
export const SHADE_CASSETTE_ROUGHNESS = 0.5
export const SHADE_CASSETTE_METALNESS = 0.0

/** Roller shade fabric – translucent grey. */
export const SHADE_FABRIC_COLOR = '#d0ccc5'
export const SHADE_FABRIC_ROUGHNESS = 0.94
export const SHADE_FABRIC_METALNESS = 0.0

/** Entry door frame – matches videowall panel. */
export const ENTRY_FRAME_COLOR = '#e2ddd5'
export const ENTRY_FRAME_ROUGHNESS = 0.78
export const ENTRY_FRAME_METALNESS = 0.0

/** LED wrap-around column – emissive blue. */
export const LED_COLUMN_COLOR = '#1040ff'
export const LED_COLUMN_EMISSIVE_INTENSITY = 1.8

// ---------------------------------------------------------------------------
// Ceiling luminaire – linear LED warm white
// ---------------------------------------------------------------------------
export const LUMINAIRE_EMISSIVE_DAY = '#f4f0df'
export const LUMINAIRE_EMISSIVE_NIGHT = '#f0dfbc'
export const LUMINAIRE_INTENSITY_DAY = 0.24
export const LUMINAIRE_INTENSITY_NIGHT = 0.44
