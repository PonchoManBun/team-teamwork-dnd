class_name SwordCoastConfig
extends RefCounted

## Geographic configuration for Sword Coast-inspired world generation.
##
## Coordinate system (tile space):
##   Y axis: negative = north (Icewind Dale), positive = south (Calimshan)
##   X axis: negative = west (Sea of Swords), positive = east (interior mountains)
##
## In isometric view the player sees:
##   Top-left = northwest (cold coast)     Top-right = northeast (cold mountains)
##   Bottom-left = southwest (warm coast)  Bottom-right = southeast (warm interior)

# Map extent in tiles — reference is 2583mi E-W × 1640mi N-S at 0.54 mi/tile
const NORTH_EXTENT: float = -1520.0   # Icewind Dale / Sea of Moving Ice
const SOUTH_EXTENT: float = 1520.0    # Calimshan / Tethyr
const WEST_EXTENT: float = -2400.0    # Deep ocean (Sea of Swords)
const EAST_EXTENT: float = 2400.0     # Interior (Anauroch approach)

# =====================================================================
#  Coordinate normalization
# =====================================================================

## 0.0 = far north (Icewind Dale), 1.0 = far south (Calimshan)
static func get_latitude(world_y: float) -> float:
	return clampf(remap(world_y, NORTH_EXTENT, SOUTH_EXTENT, 0.0, 1.0), 0.0, 1.0)

## 0.0 = far west (deep ocean), 1.0 = far east (mountains)
static func get_longitude(world_x: float) -> float:
	return clampf(remap(world_x, WEST_EXTENT, EAST_EXTENT, 0.0, 1.0), 0.0, 1.0)

# =====================================================================
#  Temperature gradient — cold north, warm south
# =====================================================================

static func get_temperature_bias(world_x: float, world_y: float) -> float:
	var lat := get_latitude(world_y)
	var lon := get_longitude(world_x)
	# Base: latitude drives temperature (0.05 arctic → 0.90 desert)
	var base_temp := lat * 0.85 + 0.05
	# Mountains are cooler (elevation cooling effect)
	var elev_cooling := maxf(0.0, lon - 0.70) * 0.25
	return clampf(base_temp - elev_cooling, 0.0, 1.0)

# =====================================================================
#  Continent shape — ocean west, land rising to mountains east
# =====================================================================

static func get_elevation_bias(world_x: float, world_y: float) -> float:
	var lon := get_longitude(world_x)
	var base: float
	# Ocean zone (lon 0.00-0.18): deep water
	if lon < 0.18:
		base = lon * 0.55  # 0.0 → 0.10
	# Coastal transition (0.18-0.28): rapid rise from water to land
	elif lon < 0.28:
		base = remap(lon, 0.18, 0.28, 0.10, 0.42)
	# Coastal lowlands (0.28-0.45): flat river valleys, farms, the "Sword Coast" proper
	elif lon < 0.45:
		base = remap(lon, 0.28, 0.45, 0.42, 0.52)
	# Interior lowlands / Dessarin Valley (0.45-0.60)
	elif lon < 0.60:
		base = remap(lon, 0.45, 0.60, 0.52, 0.58)
	# Foothills (0.60-0.78)
	elif lon < 0.78:
		base = remap(lon, 0.60, 0.78, 0.58, 0.72)
	# Mountain ranges (0.78-1.0)
	else:
		base = remap(lon, 0.78, 1.0, 0.72, 0.92)
	return base

# =====================================================================
#  Mountain ridges — specific geographic features
# =====================================================================

## Spine of the World: massive east-west ridge at latitude ~0.12
## The great barrier between Icewind Dale and the rest of the Sword Coast
static func get_spine_of_the_world(world_x: float, world_y: float) -> float:
	var lat := get_latitude(world_y)
	var lon := get_longitude(world_x)
	# Centered at lat 0.12, very narrow but tall
	var dist := absf(lat - 0.12) / 0.025
	var ridge := exp(-dist * dist) * 0.45
	# Extends across the continent but not into ocean
	if lon < 0.25:
		ridge *= _smooth(0.15, 0.25, lon)
	return ridge

## Sword Mountains: arc-shaped range between Neverwinter and Waterdeep
static func get_sword_mountains(world_x: float, world_y: float) -> float:
	var lat := get_latitude(world_y)
	var lon := get_longitude(world_x)
	# Elliptical cluster centered lat 0.35, lon 0.52
	var dx := (lon - 0.52) / 0.07
	var dy := (lat - 0.35) / 0.05
	var dist_sq := dx * dx + dy * dy
	return exp(-dist_sq) * 0.22

## Cloud Peaks: east-west ridge forming Amn's northern border
static func get_cloud_peaks(world_x: float, world_y: float) -> float:
	var lat := get_latitude(world_y)
	var lon := get_longitude(world_x)
	var dist := absf(lat - 0.73) / 0.022
	var ridge := exp(-dist * dist) * 0.28
	if lon < 0.30:
		ridge *= _smooth(0.20, 0.30, lon)
	return ridge

## Small Teeth: parallel ridge south of Cloud Peaks (Amn's southern border)
static func get_small_teeth(world_x: float, world_y: float) -> float:
	var lat := get_latitude(world_y)
	var lon := get_longitude(world_x)
	var dist := absf(lat - 0.82) / 0.020
	var ridge := exp(-dist * dist) * 0.22
	if lon < 0.30:
		ridge *= _smooth(0.22, 0.32, lon)
	return ridge

## Combined elevation from all mountain features
static func get_mountain_ridges(world_x: float, world_y: float) -> float:
	return (get_spine_of_the_world(world_x, world_y)
		+ get_sword_mountains(world_x, world_y)
		+ get_cloud_peaks(world_x, world_y)
		+ get_small_teeth(world_x, world_y))

# =====================================================================
#  Moisture bias — wetter near coast, rain shadow east of mountains
# =====================================================================

static func get_moisture_bias(world_x: float, world_y: float) -> float:
	var lon := get_longitude(world_x)
	var lat := get_latitude(world_y)
	# Coastal moisture: strong near ocean, fading inland
	var coast_wet := maxf(0.0, 1.0 - lon * 1.8) * 0.35
	# Rain shadow east of the main mountain spine
	var rain_shadow := maxf(0.0, lon - 0.78) * 0.7
	# Calim Desert: extremely dry far south
	var south_dry := 0.0
	if lat > 0.88:
		south_dry = (lat - 0.88) * 2.5
	# Icewind Dale: dry cold (low moisture = less precipitation)
	var north_dry := 0.0
	if lat < 0.10:
		north_dry = (0.10 - lat) * 1.5
	return clampf(0.35 + coast_wet - rain_shadow - south_dry - north_dry, 0.0, 1.0)

# =====================================================================
#  Named region overlays — iconic Sword Coast locations
# =====================================================================

enum Region {
	NONE,
	MERE_OF_DEAD_MEN,      # Vast coastal swamp between Neverwinter and Waterdeep
	NEVERWINTER_WOOD,       # Dense ancient forest warmed by Mount Hotenow
	MOUNT_HOTENOW,          # Active volcano within Neverwinter Wood
	LURKWOOD,               # Great northern forest south of the Spine
	HIGH_FOREST,            # Largest ancient forest in Faerun
	CLOAKWOOD,              # Thick fey-haunted forest south of Baldur's Gate
	EVERMOORS,              # Boggy troll-infested highlands
	FIELDS_OF_THE_DEAD,     # Open battle-scarred plains
	CALIM_DESERT,           # Ancient genie-war wasteland
	HIGH_MOOR,              # Elevated windswept scrubland
	TROLLBARK_FOREST,       # Troll-infested forest with bogs
	KRYPTGARDEN_FOREST,     # Small dense forest (green dragon lair)
}

## Determine which named region a world coordinate falls within.
## Regions are checked most-specific first (Mount Hotenow before Neverwinter Wood).
static func get_region(world_x: float, world_y: float) -> Region:
	var lat := get_latitude(world_y)
	var lon := get_longitude(world_x)

	# Mount Hotenow — tiny volcanic zone (most specific, check first)
	if _in_ellipse(lat, lon, 0.295, 0.42, 0.012, 0.012):
		return Region.MOUNT_HOTENOW

	# Mere of Dead Men — large coastal swamp, lat ~0.33, hugging the coast
	if _in_ellipse(lat, lon, 0.33, 0.28, 0.045, 0.05):
		return Region.MERE_OF_DEAD_MEN

	# Neverwinter Wood — large forest east of coast
	if _in_ellipse(lat, lon, 0.30, 0.40, 0.04, 0.07):
		return Region.NEVERWINTER_WOOD

	# Kryptgarden Forest — small dense forest near Waterdeep
	if _in_ellipse(lat, lon, 0.40, 0.38, 0.02, 0.03):
		return Region.KRYPTGARDEN_FOREST

	# Lurkwood — northern forest south of the Spine
	if _in_ellipse(lat, lon, 0.20, 0.42, 0.035, 0.09):
		return Region.LURKWOOD

	# Evermoors — boggy highlands northeast of Waterdeep
	if _in_ellipse(lat, lon, 0.37, 0.56, 0.035, 0.05):
		return Region.EVERMOORS

	# High Forest — massive ancient forest in the east-center
	if _in_ellipse(lat, lon, 0.40, 0.64, 0.09, 0.10):
		return Region.HIGH_FOREST

	# High Moor — elevated scrubland
	if _in_ellipse(lat, lon, 0.50, 0.55, 0.04, 0.06):
		return Region.HIGH_MOOR

	# Trollbark Forest — troll-infested bogs between Baldur's Gate and Daggerford
	if _in_ellipse(lat, lon, 0.58, 0.38, 0.03, 0.05):
		return Region.TROLLBARK_FOREST

	# Fields of the Dead — open plains in the Western Heartlands
	if _in_ellipse(lat, lon, 0.54, 0.42, 0.045, 0.08):
		return Region.FIELDS_OF_THE_DEAD

	# Cloakwood — thick forest south of Baldur's Gate
	if _in_ellipse(lat, lon, 0.65, 0.34, 0.025, 0.05):
		return Region.CLOAKWOOD

	# Calim Desert — far south
	if _in_ellipse(lat, lon, 0.93, 0.42, 0.055, 0.14):
		return Region.CALIM_DESERT

	return Region.NONE

## Returns [elevation_mod, moisture_mod, temperature_mod] for a region.
## These are added to the blended noise values to push terrain toward
## the region's characteristic biome.
static func get_region_modifiers(region: Region) -> Array:
	match region:
		Region.MERE_OF_DEAD_MEN:
			# Vast swamp: flatten elevation, max moisture
			return [-0.18, 0.35, 0.0]
		Region.NEVERWINTER_WOOD:
			# Dense forest: moderate elevation, high moisture, slight warmth (geothermal)
			return [0.0, 0.22, 0.06]
		Region.MOUNT_HOTENOW:
			# Active volcano: very high elevation, extreme heat
			return [0.35, 0.0, 0.45]
		Region.LURKWOOD:
			# Great northern forest: moderate elevation, high moisture, slightly cold
			return [0.0, 0.20, -0.05]
		Region.HIGH_FOREST:
			# Massive ancient forest: slightly elevated, very moist
			return [0.05, 0.28, 0.0]
		Region.CLOAKWOOD:
			# Thick fey forest: moderate elevation, high moisture, warm
			return [0.0, 0.25, 0.05]
		Region.EVERMOORS:
			# Boggy troll highlands: elevated, very wet, cold
			return [0.10, 0.32, -0.06]
		Region.FIELDS_OF_THE_DEAD:
			# Flat open plains with burial mounds: low elevation, moderate dryness
			return [-0.06, -0.12, 0.0]
		Region.CALIM_DESERT:
			# Genie-war wasteland: flat, bone dry, extremely hot
			return [-0.02, -0.45, 0.18]
		Region.HIGH_MOOR:
			# Elevated scrubland: raised, moderately dry, cold winds
			return [0.10, -0.15, -0.04]
		Region.TROLLBARK_FOREST:
			# Troll forest with bogs: moderate elevation, wet, mixed swamp/forest
			return [0.0, 0.20, 0.0]
		Region.KRYPTGARDEN_FOREST:
			# Dense small forest: moderate elevation, high moisture
			return [0.0, 0.22, 0.0]
		_:
			return [0.0, 0.0, 0.0]

## Display names for debug overlay
const REGION_NAMES: Dictionary = {
	Region.NONE: "",
	Region.MERE_OF_DEAD_MEN: "Mere of Dead Men",
	Region.NEVERWINTER_WOOD: "Neverwinter Wood",
	Region.MOUNT_HOTENOW: "Mount Hotenow",
	Region.LURKWOOD: "Lurkwood",
	Region.HIGH_FOREST: "High Forest",
	Region.CLOAKWOOD: "Cloakwood",
	Region.EVERMOORS: "Evermoors",
	Region.FIELDS_OF_THE_DEAD: "Fields of the Dead",
	Region.CALIM_DESERT: "Calim Desert",
	Region.HIGH_MOOR: "High Moor",
	Region.TROLLBARK_FOREST: "Trollbark Forest",
	Region.KRYPTGARDEN_FOREST: "Kryptgarden Forest",
}

# =====================================================================
#  Hex coordinate conversions
# =====================================================================

## Convert hex row to latitude (0.0-1.0)
static func hex_to_latitude(row: int) -> float:
	return clampf(float(row) / float(WorldConstants.HEX_ROWS - 1), 0.0, 1.0)

## Convert hex col to longitude (0.0-1.0)
static func hex_to_longitude(col: int) -> float:
	return clampf(float(col) / float(WorldConstants.HEX_COLS - 1), 0.0, 1.0)

## Get the named region at a hex coordinate
static func get_hex_region(col: int, row: int) -> Region:
	var lat := hex_to_latitude(row)
	var lon := hex_to_longitude(col)
	# Convert normalized coords to world coords for the existing get_region function
	var world_x := lon * (EAST_EXTENT - WEST_EXTENT) + WEST_EXTENT
	var world_y := lat * (SOUTH_EXTENT - NORTH_EXTENT) + NORTH_EXTENT
	return get_region(world_x, world_y)

# =====================================================================
#  Helpers
# =====================================================================

static func _in_ellipse(lat: float, lon: float, c_lat: float, c_lon: float, r_lat: float, r_lon: float) -> bool:
	var dx := (lon - c_lon) / r_lon
	var dy := (lat - c_lat) / r_lat
	return (dx * dx + dy * dy) <= 1.0

## Attempt to get the distance from the edge of an ellipse (0=center, 1=edge, >1=outside)
static func _ellipse_distance(lat: float, lon: float, c_lat: float, c_lon: float, r_lat: float, r_lon: float) -> float:
	var dx := (lon - c_lon) / r_lon
	var dy := (lat - c_lat) / r_lat
	return sqrt(dx * dx + dy * dy)

## Attempt smooth transition for blending values
static func _smooth(edge0: float, edge1: float, x: float) -> float:
	var t := clampf((x - edge0) / (edge1 - edge0), 0.0, 1.0)
	return t * t * (3.0 - 2.0 * t)
