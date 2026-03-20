extends Node2D

@onready var camera: Camera2D = $Camera2D
@onready var strategic_view: Node2D = $StrategicView
@onready var tactical_view: Node2D = $TacticalView
@onready var chunk_manager: ChunkManager = $TacticalView/ChunkManager

var world_data: WorldData
var world_generator: WorldGenerator
var hex_data: HexMapData
var hex_subtile: HexSubTileRenderer
var map_controller: MapController
var tactical_generator: TacticalGenerator
var hex_travel: HexTravel
var world_seed: int = 0

# D&D game systems
var player_character: CharacterData
var entity_manager: EntityManager
var turn_manager: TurnManager
var tactical_controller: TacticalController
var combat_manager: CombatManager
var encounter_manager: EncounterManager
var tactical_ui: TacticalUI
var static_map: StaticMap
var current_map_name: String = ""
var last_player_hex: Vector2i = Vector2i(-1, -1)

# Camera control
const CAMERA_SPEED: float = 400.0
const ZOOM_SPEED: float = 0.1
const MIN_ZOOM: float = 0.03
const MAX_ZOOM: float = 3.0

# Debug overlay
var debug_label: Label

# Scale bar
var scale_bar_container: Control
var scale_bar_rect: ColorRect
var scale_bar_label: Label

# Atlas switching
var current_atlas_variant: int = 0  # 0=DawnLike, 1=procedural fallback
const ATLAS_VARIANTS: Array[String] = [
	"terrain_atlas.png",
]
const HEX_ATLAS_VARIANTS: Array[String] = [
	"hex_atlas.png",
]

func _ready() -> void:
	world_seed = randi()
	print("World seed: ", world_seed)

	# Initialize data layers
	world_data = WorldData.new()
	world_generator = WorldGenerator.new(world_seed, world_data)

	# Initialize hex map data
	hex_data = HexMapData.new()
	hex_data.load_from_json("res://assets/hex_terrain.json")

	# Initialize travel system
	hex_travel = HexTravel.new(hex_data)

	# Create tilesets
	var tactical_tileset := _create_tactical_tileset()

	# Setup hex sub-tile renderer (strategic view)
	hex_subtile = HexSubTileRenderer.new()
	hex_subtile.name = "HexSubTileRenderer"
	strategic_view.add_child(hex_subtile)
	hex_subtile.setup(hex_data)

	# Link sub-tile terrain data to world generator so tactical tiles
	# match the terrain shown at their position on the hex map
	world_generator.set_sub_tile_terrain(hex_subtile.sub_tile_terrain, hex_subtile.SUB_TILE_SIZE)

	# Setup chunk manager (tactical view)
	chunk_manager.setup(world_data, world_generator, tactical_tileset)

	# Setup tactical generator
	tactical_generator = TacticalGenerator.new(world_generator, world_data, hex_data)

	# Setup map controller
	map_controller = MapController.new()
	map_controller.name = "MapController"
	add_child(map_controller)
	map_controller.setup(camera, strategic_view, tactical_view, tactical_generator, chunk_manager)

	# Initial camera position — center of hex map
	var center_hex := HexUtils.hex_to_pixel(WorldConstants.HEX_COLS / 2, WorldConstants.HEX_ROWS / 2)
	camera.position = center_hex

	# --- D&D Game Systems ---
	_setup_game_systems()

	# Debug overlay
	_setup_debug_overlay()

	# Phase 1 verification: test dice + character
	_verify_phase1()

	# Start directly on the town map
	_load_static_map.call_deferred("town")

func _process(delta: float) -> void:
	_handle_camera_input(delta)
	# Follow player sprite
	if tactical_controller and tactical_controller.active and entity_manager.player_entity:
		var player_spr := entity_manager.get_sprite(entity_manager.player_entity)
		if player_spr:
			camera.position = camera.position.lerp(player_spr.position, 5.0 * delta)
	# Generate chunks only for procedural maps
	if map_controller.is_tactical() and not tactical_controller.use_static_map:
		chunk_manager.update_chunks(camera.global_position)
	# Update tactical UI
	if tactical_ui and tactical_controller and tactical_controller.active:
		tactical_ui.update_hud(entity_manager.player_entity, turn_manager.movement_remaining)
	_update_debug_overlay()
	_update_scale_bar()

func _handle_camera_input(delta: float) -> void:
	# When tactical controller is active, WASD goes to player movement, not camera
	if tactical_controller and tactical_controller.active:
		return

	var move_dir := Vector2.ZERO
	if Input.is_action_pressed("ui_up") or Input.is_key_pressed(KEY_W):
		move_dir.y -= 1
	if Input.is_action_pressed("ui_down") or Input.is_key_pressed(KEY_S):
		move_dir.y += 1
	if Input.is_action_pressed("ui_left") or Input.is_key_pressed(KEY_A):
		move_dir.x -= 1
	if Input.is_action_pressed("ui_right") or Input.is_key_pressed(KEY_D):
		move_dir.x += 1

	if move_dir != Vector2.ZERO:
		camera.position += move_dir.normalized() * CAMERA_SPEED * delta / camera.zoom.x

func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseButton:
		var mouse_event := event as InputEventMouseButton
		if mouse_event.pressed:
			# Zoom only allowed in tactical view (hex map has fixed zoom)
			if mouse_event.button_index == MOUSE_BUTTON_WHEEL_UP:
				if map_controller.is_tactical():
					_zoom_camera(ZOOM_SPEED)
			elif mouse_event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
				if map_controller.is_tactical():
					_zoom_camera(-ZOOM_SPEED)
			elif mouse_event.button_index == MOUSE_BUTTON_LEFT:
				_on_click(mouse_event.global_position)

	if event is InputEventKey and event.is_pressed() and not event.is_echo():
		var key_event := event as InputEventKey

		# When tactical controller is active, route WASD + number keys to it
		if tactical_controller and tactical_controller.active:
			match key_event.keycode:
				KEY_W, KEY_A, KEY_S, KEY_D, KEY_1, KEY_2, KEY_3, KEY_4, KEY_5, KEY_6:
					tactical_controller.handle_input(event)
					return

		# Save game (F5)
		if key_event.keycode == KEY_F5:
			_save_game()
		# Load game (F9)
		elif key_event.keycode == KEY_F9:
			_load_game()
		# Escape or Space: toggle between strategic and tactical views
		elif key_event.keycode == KEY_ESCAPE or key_event.keycode == KEY_SPACE:
			if map_controller.is_tactical():
				# Save player's current position before zooming out
				_save_player_hex()
				if tactical_controller and tactical_controller.active:
					tactical_controller.deactivate()
				if tactical_ui:
					tactical_ui.hide_ui()
				map_controller.exit_hex(last_player_hex)
			elif map_controller.is_strategic():
				# Zoom back in to player's current hex
				_return_to_player_hex()

func _on_click(_screen_pos: Vector2) -> void:
	if map_controller.is_strategic():
		# Strategic view: inspect hex with skill check
		var world_pos := camera.get_global_mouse_position()
		var hex_coord := HexUtils.pixel_to_hex(world_pos)
		if not HexUtils.is_valid_hex(hex_coord.x, hex_coord.y):
			return
		var hex_state := hex_data.get_hex_v(hex_coord)
		if hex_state == null:
			return
		_inspect_hex(hex_coord, hex_state)

func _zoom_camera(amount: float) -> void:
	var new_zoom := camera.zoom.x + amount
	new_zoom = clampf(new_zoom, MIN_ZOOM, MAX_ZOOM)
	camera.zoom = Vector2(new_zoom, new_zoom)

# =====================================================================
#  Atlas switching (press 1-4)
# =====================================================================

func _switch_atlas(variant: int) -> void:
	if variant < 0 or variant >= ATLAS_VARIANTS.size():
		return
	current_atlas_variant = variant
	var variant_names := ["DawnLike"]
	print("Switched to atlas: ", variant_names[variant])
	# TODO: Reload tilesets with new atlas textures when art is available

# =====================================================================
#  Tileset creation
# =====================================================================

func _create_tactical_tileset() -> TileSet:
	var tileset := TileSet.new()
	tileset.tile_shape = TileSet.TILE_SHAPE_SQUARE
	tileset.tile_size = Vector2i(WorldConstants.TILE_WIDTH, WorldConstants.TILE_HEIGHT)

	var atlas_path := "res://assets/tilesets/sprites/terrain_atlas.png"
	var texture: Texture2D = null
	if ResourceLoader.exists(atlas_path):
		texture = load(atlas_path)
	else:
		texture = _generate_square_atlas_texture()

	var source := TileSetAtlasSource.new()
	source.texture = texture
	source.texture_region_size = Vector2i(WorldConstants.TILE_WIDTH, WorldConstants.TILE_HEIGHT)

	for row in range(WorldConstants.ATLAS_ROWS):
		for col in range(WorldConstants.ATLAS_COLUMNS):
			source.create_tile(Vector2i(col, row))

	tileset.add_source(source, 0)

	# Custom data layers
	tileset.add_custom_data_layer()
	tileset.set_custom_data_layer_name(0, "tile_type")
	tileset.set_custom_data_layer_type(0, TYPE_INT)

	return tileset


func _generate_square_atlas_texture() -> ImageTexture:
	var tile_w := WorldConstants.TILE_WIDTH
	var tile_h := WorldConstants.TILE_HEIGHT
	var cols := WorldConstants.ATLAS_COLUMNS
	var rows := WorldConstants.ATLAS_ROWS

	var img := Image.create(cols * tile_w, rows * tile_h, false, Image.FORMAT_RGBA8)
	img.fill(Color(0, 0, 0, 0))

	for tile_type_val: int in WorldConstants.TILE_COLORS:
		var color: Color = WorldConstants.TILE_COLORS[tile_type_val]
		var row: int = tile_type_val
		for variant in range(WorldConstants.VARIANT_COUNT):
			var shifted := color
			if variant == 1:
				shifted = color.lightened(0.08)
			elif variant == 2:
				shifted = color.darkened(0.08)
			elif variant == 3:
				shifted = color.lightened(0.04).darkened(0.04)
			_draw_square(img, variant * tile_w, row * tile_h, tile_w, tile_h, shifted)
		for col in range(4, cols):
			_draw_square(img, col * tile_w, row * tile_h, tile_w, tile_h, Color(color, 0.5))

	return ImageTexture.create_from_image(img)


func _draw_square(img: Image, offset_x: int, offset_y: int, w: int, h: int, color: Color) -> void:
	var border_color := color.darkened(0.3)
	var highlight_color := color.lightened(0.15)
	for y in range(h):
		for x in range(w):
			var px: int = offset_x + x
			var py: int = offset_y + y
			if x == 0 or x == w - 1 or y == 0 or y == h - 1:
				img.set_pixel(px, py, border_color)
			elif y < h / 2:
				img.set_pixel(px, py, highlight_color)
			else:
				img.set_pixel(px, py, color)


# =====================================================================
#  Debug overlay
# =====================================================================

func _setup_debug_overlay() -> void:
	var canvas := CanvasLayer.new()
	canvas.name = "DebugOverlay"
	canvas.layer = 100
	add_child(canvas)

	debug_label = Label.new()
	debug_label.position = Vector2(10, 10)
	debug_label.add_theme_color_override("font_color", Color.WHITE)
	debug_label.add_theme_color_override("font_shadow_color", Color.BLACK)
	debug_label.add_theme_constant_override("shadow_offset_x", 1)
	debug_label.add_theme_constant_override("shadow_offset_y", 1)
	canvas.add_child(debug_label)

	# Scale bar
	scale_bar_container = Control.new()
	scale_bar_container.set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	scale_bar_container.position = Vector2(20, -50)
	canvas.add_child(scale_bar_container)

	scale_bar_rect = ColorRect.new()
	scale_bar_rect.color = Color.WHITE
	scale_bar_rect.size = Vector2(100, 4)
	scale_bar_container.add_child(scale_bar_rect)

	scale_bar_label = Label.new()
	scale_bar_label.position = Vector2(0, -20)
	scale_bar_label.add_theme_color_override("font_color", Color.WHITE)
	scale_bar_label.add_theme_color_override("font_shadow_color", Color.BLACK)
	scale_bar_label.add_theme_constant_override("shadow_offset_x", 1)
	scale_bar_label.add_theme_constant_override("shadow_offset_y", 1)
	scale_bar_container.add_child(scale_bar_label)

func _update_debug_overlay() -> void:
	if not debug_label:
		return

	var fps := Engine.get_frames_per_second()
	var cam_pos := camera.global_position
	var view_name := "Strategic" if map_controller.is_strategic() else "Tactical"
	var variant_names := ["DawnLike"]

	var line1 := "FPS: %d | View: %s | Zoom: %.2fx | Atlas: %s" % [
		fps, view_name, camera.zoom.x, variant_names[current_atlas_variant]]

	var line2 := ""
	var line3 := ""

	if map_controller.is_strategic():
		# Show hex coordinates
		var hex := HexUtils.pixel_to_hex(cam_pos)
		var hex_state := hex_data.get_hex_v(hex)
		var terrain_name := "---"
		if hex_state:
			terrain_name = WorldConstants.TILE_NAMES[hex_state.terrain]

		line2 = "Hex: (%d, %d) | Terrain: %s | Hexes: %d" % [
			hex.x, hex.y, terrain_name, hex_data.get_hex_count()]

		# Show region
		var region := SwordCoastConfig.get_hex_region(hex.x, hex.y)
		var region_name: String = SwordCoastConfig.REGION_NAMES[region]
		if region_name != "":
			line3 = "Region: %s" % region_name

		line2 += "\nClick hex to inspect | Escape/Space to zoom in"
	else:
		# Show tactical tile coordinates with geographic context
		var tile_x := cam_pos.x / float(WorldConstants.TILE_WIDTH)
		var tile_y := cam_pos.y / float(WorldConstants.TILE_HEIGHT)
		var chunks := chunk_manager.get_chunk_count()
		var active := map_controller.get_active_hex()

		line2 = "Tile: (%.0f, %.0f) | Chunks: %d | Hex: (%d, %d)" % [
			tile_x, tile_y, chunks, active.x, active.y]

		# Use geographic context for correct lat/lon display
		var geo_x := world_generator.geo_center.x + (tile_x - world_generator.tile_center.x) * world_generator.tile_to_geo_scale
		var geo_y := world_generator.geo_center.y + (tile_y - world_generator.tile_center.y) * world_generator.tile_to_geo_scale
		var lat := SwordCoastConfig.get_latitude(geo_y)
		var lon := SwordCoastConfig.get_longitude(geo_x)
		var region := SwordCoastConfig.get_region(geo_x, geo_y)
		var region_name: String = SwordCoastConfig.REGION_NAMES[region]
		if region_name != "":
			line3 = "Region: %s | Lat: %.2f | Lon: %.2f" % [region_name, lat, lon]
		else:
			line3 = "Lat: %.2f | Lon: %.2f | %.1f ft/tile" % [lat, lon, WorldConstants.FEET_PER_TILE]

		line3 += "\nPress Escape or Space to zoom out"

	debug_label.text = line1 + "\n" + line2
	if line3 != "":
		debug_label.text += "\n" + line3

func _update_scale_bar() -> void:
	if not scale_bar_rect or not scale_bar_label:
		return

	if map_controller.is_strategic():
		var miles_per_pixel := WorldConstants.MILES_PER_HEX / (float(WorldConstants.HEX_WIDTH) * camera.zoom.x)
		var nice_distances := [1, 2, 5, 10, 25, 50, 100, 250, 500, 1000]
		var nice_miles: int = nice_distances[0]
		for d in nice_distances:
			var bar_px := float(d) / miles_per_pixel
			if bar_px >= 80.0 and bar_px <= 200.0:
				nice_miles = d
				break
			if bar_px > 200.0:
				break
			nice_miles = d
		var bar_width := float(nice_miles) / miles_per_pixel
		scale_bar_rect.size.x = bar_width
		scale_bar_label.text = "%d mi" % nice_miles
	else:
		# Tactical view: display in feet (2.5 ft per tile)
		var feet_per_pixel := WorldConstants.FEET_PER_TILE / (float(WorldConstants.TILE_WIDTH) * camera.zoom.x)
		var nice_feet := [5, 10, 25, 50, 100, 250, 500, 1000, 2500, 5000]
		var nice_ft: int = nice_feet[0]
		for d in nice_feet:
			var bar_px := float(d) / feet_per_pixel
			if bar_px >= 80.0 and bar_px <= 200.0:
				nice_ft = d
				break
			if bar_px > 200.0:
				break
			nice_ft = d
		var bar_width := float(nice_ft) / feet_per_pixel
		scale_bar_rect.size.x = bar_width
		scale_bar_label.text = "%d ft" % nice_ft

# =====================================================================
#  D&D Game Systems
# =====================================================================

func _setup_game_systems() -> void:
	# Create player character
	player_character = TestCharacter.create_fighter()
	print("[D&D] Created: %s (Level %d %s %s, HP %d/%d, AC %d)" % [
		player_character.character_name, player_character.level,
		player_character.get_race_name(), player_character.get_class_name_str(),
		player_character.current_hp, player_character.max_hp, player_character.base_ac])

	# Entity Manager — child of TacticalView so sprites render in world space
	entity_manager = EntityManager.new()
	entity_manager.name = "EntityManager"
	tactical_view.add_child(entity_manager)

	# Turn Manager
	turn_manager = TurnManager.new()

	# Tactical Controller
	tactical_controller = TacticalController.new()
	tactical_controller.setup(entity_manager, turn_manager, world_data)

	# Encounter Manager
	encounter_manager = EncounterManager.new()
	encounter_manager.setup(world_data, entity_manager)

	# Combat Manager
	combat_manager = CombatManager.new()
	combat_manager.setup(entity_manager, turn_manager, tactical_controller, world_data)
	tactical_controller.combat_manager = combat_manager

	# Tactical UI
	tactical_ui = TacticalUI.new()
	tactical_ui.name = "TacticalUI"
	add_child(tactical_ui)
	tactical_ui.hide_ui()

	# Wire combat manager to UI
	combat_manager.combat_log = tactical_ui.combat_log
	combat_manager.initiative_panel = tactical_ui.initiative_panel
	combat_manager.action_hotbar = tactical_ui.action_hotbar

	# Connect signals
	map_controller.hex_entered.connect(_on_hex_entered)
	map_controller.hex_exited.connect(_on_hex_exited)
	map_controller.view_changed.connect(_on_view_changed)
	combat_manager.combat_ended.connect(_on_combat_ended)


func _load_static_map(map_name: String, spawn_override: Vector2i = Vector2i(-1, -1)) -> void:
	# Clean up previous state
	if tactical_controller.active:
		tactical_controller.deactivate()
	if static_map:
		static_map.clear_map()
		static_map.queue_free()
		static_map = null

	# Show tactical view with procedural terrain as background
	strategic_view.visible = false
	strategic_view.modulate.a = 0.0
	tactical_view.visible = true
	tactical_view.modulate.a = 1.0
	map_controller.current_mode = MapController.ViewMode.TACTICAL
	@warning_ignore("integer_division")
	var center_hex := Vector2i(WorldConstants.HEX_COLS / 2, WorldConstants.HEX_ROWS / 2)
	map_controller.active_hex = center_hex
	last_player_hex = center_hex

	# Generate procedural terrain around the map center hex for background
	tactical_generator.generate_hex_detail(center_hex)
	var hex_pixel := HexUtils.hex_to_pixel(center_hex.x, center_hex.y)
	chunk_manager.update_chunks(hex_pixel)

	# Create and load static map — positioned at hex center
	static_map = StaticMap.new()
	static_map.name = "StaticMap_%s" % map_name
	tactical_view.add_child(static_map)

	if not static_map.load_map(map_name):
		push_error("Failed to load map: %s" % map_name)
		return

	# Position the static map centered on the hex pixel
	@warning_ignore("integer_division")
	var map_pixel_w: float = static_map.map_width * WorldConstants.TILE_WIDTH
	@warning_ignore("integer_division")
	var map_pixel_h: float = static_map.map_height * WorldConstants.TILE_HEIGHT
	static_map.position = Vector2(
		hex_pixel.x - map_pixel_w / 2.0,
		hex_pixel.y - map_pixel_h / 2.0
	)

	current_map_name = map_name

	# Connect stairs signal
	static_map.stairs_entered.connect(_on_stairs_entered)

	# Activate tactical controller with static map
	tactical_controller.activate_static(static_map, player_character, spawn_override)

	# Position camera on player spawn
	var spawn_pos := spawn_override if spawn_override.x >= 0 else static_map.player_spawn
	camera.position = static_map.position + static_map.get_pixel_center(spawn_pos)
	camera.zoom = Vector2(2.0, 2.0)

	# Generate more chunks around camera
	chunk_manager.update_chunks(camera.position)

	# Show UI
	tactical_ui.show_ui()
	tactical_ui.combat_log.add_message("Entered %s." % map_name.capitalize(), CombatLog.Level.GOOD)

	print("[Map] Loaded static map '%s' at world pos %s" % [map_name, static_map.position])


func _on_stairs_entered(target_map: String) -> void:
	tactical_ui.combat_log.add_message("Taking stairs...", CombatLog.Level.GOOD)
	# Load the target map, spawn at its stairs position (return point)
	var target_spawn := Vector2i(-1, -1)  # Use default spawn
	_load_static_map(target_map, target_spawn)


func _on_hex_entered(hex_coord: Vector2i) -> void:
	# Activate tactical controller with player
	tactical_controller.activate(hex_coord, player_character)
	tactical_ui.show_ui()

	# Update character sheet data
	tactical_ui.character_sheet.show_character(player_character)
	tactical_ui.character_sheet.visible = false  # Hidden until Shift+C

	# Check for encounter
	var hex_state := hex_data.get_hex_v(hex_coord)
	var terrain_name := "default"
	if hex_state:
		terrain_name = WorldConstants.TILE_NAMES.get(hex_state.terrain, "default")

	if encounter_manager.check_encounter(hex_coord, terrain_name):
		var player := entity_manager.player_entity
		if player:
			var enemies := encounter_manager.generate_encounter(hex_coord, terrain_name, player.tile_pos)
			if enemies.size() > 0:
				tactical_ui.combat_log.add_message("Enemies appear!", CombatLog.Level.TERRIBLE)
				tactical_ui.show_combat_ui()
				combat_manager.start_combat(enemies)


func _on_hex_exited() -> void:
	pass


func _on_view_changed(_is_tactical: bool) -> void:
	pass


func _save_player_hex() -> void:
	# Determine hex from the player's actual world position
	if entity_manager and entity_manager.player_entity:
		var player_spr := entity_manager.get_sprite(entity_manager.player_entity)
		if player_spr:
			last_player_hex = HexUtils.pixel_to_hex(player_spr.position)
			return
	# Fallback: use tactical controller's hex if player sprite unavailable
	if tactical_controller and tactical_controller.current_hex != Vector2i(-1, -1):
		last_player_hex = tactical_controller.current_hex
		return
	# Last resort: use camera position
	last_player_hex = HexUtils.pixel_to_hex(camera.position)

func _return_to_player_hex() -> void:
	var hex_coord := last_player_hex
	if not HexUtils.is_valid_hex(hex_coord.x, hex_coord.y):
		hex_coord = Vector2i(WorldConstants.HEX_COLS / 2, WorldConstants.HEX_ROWS / 2)
	map_controller.enter_hex(hex_coord)


# Terrain type -> which skill to use and what you learn
const TERRAIN_SKILLS := {
	WorldConstants.TileType.DEEP_WATER: {
		"skill": CharacterData.Skill.NATURE, "name": "Deep Ocean",
		"dc": 12, "fail": "The depths are unknowable.",
		"success": "These waters run deep and cold. Sea creatures and shipwrecks lie below.",
	},
	WorldConstants.TileType.WATER: {
		"skill": CharacterData.Skill.NATURE, "name": "Coastal Waters",
		"dc": 10, "fail": "You see water.",
		"success": "Shallow coastal waters. Fishing is good here, and ships pass frequently.",
	},
	WorldConstants.TileType.DENSE_FOREST: {
		"skill": CharacterData.Skill.NATURE, "name": "Dense Forest",
		"dc": 14, "fail": "The canopy is too thick to make out details.",
		"success": "Ancient growth — home to druids, wood elves, and dangerous beasts.",
	},
	WorldConstants.TileType.FOREST_FLOOR: {
		"skill": CharacterData.Skill.SURVIVAL, "name": "Woodland",
		"dc": 11, "fail": "Trees. Lots of trees.",
		"success": "Temperate forest with game trails. Good hunting and foraging ground.",
	},
	WorldConstants.TileType.GRASS: {
		"skill": CharacterData.Skill.SURVIVAL, "name": "Grasslands",
		"dc": 8, "fail": "Open fields stretch before you.",
		"success": "Fertile plains — farmsteads and trade roads cross this region.",
	},
	WorldConstants.TileType.SAND: {
		"skill": CharacterData.Skill.SURVIVAL, "name": "Arid Desert",
		"dc": 13, "fail": "Sand and heat. Not much else to see.",
		"success": "The Anauroch stretches endlessly. Ancient ruins lie buried beneath the dunes.",
	},
	WorldConstants.TileType.MOUNTAIN: {
		"skill": CharacterData.Skill.HISTORY, "name": "Mountains",
		"dc": 13, "fail": "Jagged peaks block your view.",
		"success": "The Spine of the World — dwarven holds and giant lairs dot these peaks.",
	},
	WorldConstants.TileType.STONE: {
		"skill": CharacterData.Skill.HISTORY, "name": "Rocky Hills",
		"dc": 11, "fail": "Rough, rocky terrain.",
		"success": "Stone hills with old quarries and cave networks. Watch for goblinoids.",
	},
	WorldConstants.TileType.SNOW: {
		"skill": CharacterData.Skill.SURVIVAL, "name": "Frozen Tundra",
		"dc": 14, "fail": "Everything is white and cold.",
		"success": "Icewind Dale — brutal cold, but hardy folk survive here. Beware frost giants.",
	},
	WorldConstants.TileType.DIRT: {
		"skill": CharacterData.Skill.HISTORY, "name": "Settled Lowlands",
		"dc": 9, "fail": "Well-trodden land.",
		"success": "A crossroads region — trade routes and small settlements dot the area.",
	},
}

const DEFAULT_HEX_INFO := {
	"skill": CharacterData.Skill.NATURE, "name": "Wilderness",
	"dc": 10, "fail": "You can't make out much from here.",
	"success": "Untamed wilderness. Anything could lurk here.",
}

const SKILL_NAMES := {
	CharacterData.Skill.NATURE: "Nature",
	CharacterData.Skill.SURVIVAL: "Survival",
	CharacterData.Skill.HISTORY: "History",
}

func _inspect_hex(hex_coord: Vector2i, hex_state: HexMapData.HexState) -> void:
	if not player_character:
		return

	var terrain: int = hex_state.terrain
	var info: Dictionary = TERRAIN_SKILLS.get(terrain, DEFAULT_HEX_INFO)
	var skill: CharacterData.Skill = info["skill"]
	var dc: int = info["dc"]
	var skill_name: String = SKILL_NAMES.get(skill, "Nature")

	# Roll the skill check
	var result := RulesEngine.ability_check(player_character, skill, dc)

	# Build the message
	var header := "=== Hex (%d, %d): %s ===" % [hex_coord.x, hex_coord.y, info["name"]]
	var roll_msg := "%s check: %s" % [skill_name, result.roll.description]
	var outcome: String
	if result.success:
		outcome = info["success"]
	else:
		outcome = info["fail"]

	# Display via debug label (visible in both views)
	debug_label.text += "\n\n" + header + "\n" + roll_msg + "\n" + outcome


func _on_combat_ended(player_won: bool) -> void:
	tactical_ui.hide_combat_ui()
	if not player_won:
		tactical_ui.combat_log.add_message("Game Over. Press Escape to return to map.", CombatLog.Level.TERRIBLE)


func _save_game() -> void:
	if not tactical_controller or not tactical_controller.active:
		return
	var player := entity_manager.player_entity
	if player:
		GameState.save(player_character, player.tile_pos, tactical_controller.current_hex)
		if tactical_ui:
			tactical_ui.combat_log.add_message("Game saved!", CombatLog.Level.GOOD)


func _load_game() -> void:
	if not GameState.has_save():
		print("[GameState] No save file found.")
		return
	var save_data := GameState.load_game()
	if save_data.is_empty():
		return
	player_character = save_data["character_data"]
	var hex_coord: Vector2i = save_data["hex_coord"]
	print("[GameState] Loaded: %s at hex %s" % [player_character.character_name, hex_coord])
	if tactical_ui:
		tactical_ui.combat_log.add_message("Game loaded!", CombatLog.Level.GOOD)


func _verify_phase1() -> void:
	# Quick verification: create character, roll attack, print result
	var test_char := TestCharacter.create_fighter()
	print("=== Phase 1 Verification ===")
	print("Character: %s (Lv%d %s %s)" % [
		test_char.character_name, test_char.level,
		test_char.get_race_name(), test_char.get_class_name_str()])
	print("HP: %d/%d | AC: %d | STR: %d (mod %+d)" % [
		test_char.current_hp, test_char.max_hp, test_char.base_ac,
		test_char.strength, test_char.get_modifier(CharacterData.Ability.STRENGTH)])
	print("Features: %s" % str(test_char.get_feature_names()))

	# Roll an attack vs AC 15
	var attack := RulesEngine.resolve_attack(
		test_char, 15, 1, 8, Damage.Type.SLASHING,
		CharacterData.Ability.STRENGTH, true)
	print("Attack vs AC 15: %s" % attack.attack_description)
	if attack.hit:
		print("  Damage: %s" % attack.damage_description)
	print("=== End Verification ===")
