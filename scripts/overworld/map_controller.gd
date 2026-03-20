class_name MapController
extends Node

## Manages switching between strategic hex view and tactical sub-tile view.
##
## Strategic view: HexMapRenderer visible, camera zoomed out
## Tactical view: ChunkManager visible, camera zoomed in
## Transition: smooth zoom animation between views

signal view_changed(is_tactical: bool)
signal hex_entered(hex_coord: Vector2i)
signal hex_exited()

enum ViewMode { STRATEGIC, TACTICAL, TRANSITIONING }

var current_mode: ViewMode = ViewMode.STRATEGIC
var active_hex: Vector2i = Vector2i(-1, -1)

var camera: Camera2D
var strategic_view: Node2D
var tactical_view: Node2D
var tactical_generator: TacticalGenerator
var chunk_manager: ChunkManager

# Zoom levels
const STRATEGIC_ZOOM := Vector2(0.5, 0.5)
const TACTICAL_ZOOM := Vector2(1.0, 1.0)
const TRANSITION_DURATION := 2.0

func setup(cam: Camera2D, strat: Node2D, tact: Node2D, gen: TacticalGenerator, chunks: ChunkManager = null) -> void:
	camera = cam
	strategic_view = strat
	tactical_view = tact
	tactical_generator = gen
	chunk_manager = chunks

	# Start in strategic view
	_show_strategic()

func _show_strategic() -> void:
	current_mode = ViewMode.STRATEGIC
	strategic_view.visible = true
	strategic_view.modulate.a = 1.0
	tactical_view.visible = false
	tactical_view.modulate.a = 0.0
	camera.zoom = STRATEGIC_ZOOM
	view_changed.emit(false)

func _show_tactical() -> void:
	current_mode = ViewMode.TACTICAL
	strategic_view.visible = false
	strategic_view.modulate.a = 0.0
	tactical_view.visible = true
	tactical_view.modulate.a = 1.0
	camera.zoom = TACTICAL_ZOOM
	view_changed.emit(true)

## Animate transition from strategic to tactical view for a hex.
## Uses a Google Earth-style continuous zoom with cross-fade between views.
func enter_hex(hex_coord: Vector2i) -> void:
	if current_mode == ViewMode.TRANSITIONING:
		return

	active_hex = hex_coord
	current_mode = ViewMode.TRANSITIONING

	# Generate tactical detail for this hex
	tactical_generator.generate_hex_detail(hex_coord)

	# Get target position (hex center in pixel space)
	var hex_pixel := HexUtils.hex_to_pixel(hex_coord.x, hex_coord.y)

	# Show both views during transition for Google Earth effect
	strategic_view.visible = true
	tactical_view.visible = true
	strategic_view.modulate.a = 1.0
	tactical_view.modulate.a = 0.0

	# Animate zoom + pan + cross-fade
	var tween := camera.create_tween()
	tween.set_parallel(true)
	tween.tween_property(camera, "zoom",
		TACTICAL_ZOOM, TRANSITION_DURATION) \
		.set_ease(Tween.EASE_IN_OUT).set_trans(Tween.TRANS_CUBIC)
	tween.tween_property(camera, "position",
		hex_pixel, TRANSITION_DURATION) \
		.set_ease(Tween.EASE_IN_OUT).set_trans(Tween.TRANS_CUBIC)
	# Cross-fade: strategic fades out, tactical fades in
	tween.tween_property(strategic_view, "modulate:a",
		0.0, TRANSITION_DURATION) \
		.set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_CUBIC)
	tween.tween_property(tactical_view, "modulate:a",
		1.0, TRANSITION_DURATION) \
		.set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	tween.chain().tween_callback(_switch_to_tactical.bind(hex_coord))

## Animate transition back from tactical to strategic view.
## Uses Google Earth-style zoom out with cross-fade.
func exit_hex(target_hex: Vector2i = Vector2i(-1, -1)) -> void:
	if current_mode == ViewMode.TRANSITIONING:
		return
	if current_mode != ViewMode.TACTICAL:
		return

	current_mode = ViewMode.TRANSITIONING

	# Use provided target hex, or fall back to active_hex
	var zoom_hex := target_hex if HexUtils.is_valid_hex(target_hex.x, target_hex.y) else active_hex
	var hex_pixel := HexUtils.hex_to_pixel(zoom_hex.x, zoom_hex.y)

	# Show both views during transition
	strategic_view.visible = true
	tactical_view.visible = true
	strategic_view.modulate.a = 0.0
	tactical_view.modulate.a = 1.0

	var tween := camera.create_tween()
	tween.set_parallel(true)
	tween.tween_property(camera, "zoom",
		STRATEGIC_ZOOM, TRANSITION_DURATION) \
		.set_ease(Tween.EASE_IN_OUT).set_trans(Tween.TRANS_CUBIC)
	tween.tween_property(camera, "position",
		hex_pixel, TRANSITION_DURATION) \
		.set_ease(Tween.EASE_IN_OUT).set_trans(Tween.TRANS_CUBIC)
	# Cross-fade: tactical fades out, strategic fades in
	tween.tween_property(tactical_view, "modulate:a",
		0.0, TRANSITION_DURATION) \
		.set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_CUBIC)
	tween.tween_property(strategic_view, "modulate:a",
		1.0, TRANSITION_DURATION) \
		.set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	tween.chain().tween_callback(_switch_to_strategic)

func _switch_to_tactical(hex_coord: Vector2i) -> void:
	_show_tactical()
	hex_entered.emit(hex_coord)

func _switch_to_strategic() -> void:
	active_hex = Vector2i(-1, -1)
	if chunk_manager:
		chunk_manager.clear_all()
	_show_strategic()
	hex_exited.emit()

func is_tactical() -> bool:
	return current_mode == ViewMode.TACTICAL

func is_strategic() -> bool:
	return current_mode == ViewMode.STRATEGIC

func get_active_hex() -> Vector2i:
	return active_hex
