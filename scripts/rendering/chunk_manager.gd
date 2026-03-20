class_name ChunkManager
extends Node2D

var world_data: WorldData
var world_generator: WorldGenerator
var tileset: TileSet

var active_renderers: Dictionary = {}  # Vector2i -> ChunkRenderer
var _last_camera_chunk: Vector2i = Vector2i(999999, 999999)  # Force initial load

func setup(data: WorldData, generator: WorldGenerator, ts: TileSet) -> void:
	world_data = data
	world_generator = generator
	tileset = ts

func update_chunks(camera_position: Vector2) -> void:
	var camera_chunk := _camera_to_chunk(camera_position)

	# Only update if camera moved to a new chunk
	if camera_chunk == _last_camera_chunk:
		return
	_last_camera_chunk = camera_chunk

	var needed_chunks: Dictionary = {}
	var rd := WorldConstants.RENDER_DISTANCE

	# Determine which chunks should be loaded
	for cx in range(camera_chunk.x - rd, camera_chunk.x + rd + 1):
		for cy in range(camera_chunk.y - rd, camera_chunk.y + rd + 1):
			var coord := Vector2i(cx, cy)
			needed_chunks[coord] = true

	# Unload chunks that are no longer needed
	var to_remove: Array[Vector2i] = []
	for coord: Vector2i in active_renderers:
		if not needed_chunks.has(coord):
			to_remove.append(coord)

	for coord in to_remove:
		_unload_chunk(coord)

	# Load new chunks
	for coord: Vector2i in needed_chunks:
		if not active_renderers.has(coord):
			_load_chunk(coord)

func _load_chunk(chunk_coord: Vector2i) -> void:
	# Generate data if needed
	world_generator.generate_chunk(chunk_coord)

	# Create renderer
	var renderer := ChunkRenderer.new()
	renderer.name = "Chunk_%d_%d" % [chunk_coord.x, chunk_coord.y]

	# Position the chunk renderer — top-down grid: simply offset by tile count * tile size
	var origin := WorldData.chunk_to_world(chunk_coord)
	var px: float = origin.x * WorldConstants.TILE_WIDTH
	var py: float = origin.y * WorldConstants.TILE_HEIGHT
	renderer.position = Vector2(px, py)

	add_child(renderer)
	renderer.setup(chunk_coord, world_data, tileset)
	active_renderers[chunk_coord] = renderer

func _unload_chunk(chunk_coord: Vector2i) -> void:
	if active_renderers.has(chunk_coord):
		var renderer: ChunkRenderer = active_renderers[chunk_coord]
		renderer.queue_free()
		active_renderers.erase(chunk_coord)
		# Don't free the data — it stays in WorldData for regeneration

func _camera_to_chunk(camera_pos: Vector2) -> Vector2i:
	# Convert camera pixel position to tile coordinate (top-down grid)
	var tx := camera_pos.x / float(WorldConstants.TILE_WIDTH)
	var ty := camera_pos.y / float(WorldConstants.TILE_HEIGHT)
	var tile_coord := Vector2i(floori(tx), floori(ty))
	return WorldData.world_to_chunk(tile_coord)

func clear_all() -> void:
	for coord: Vector2i in active_renderers:
		var renderer: ChunkRenderer = active_renderers[coord]
		renderer.queue_free()
	active_renderers.clear()
	_last_camera_chunk = Vector2i(999999, 999999)

func get_chunk_count() -> int:
	return active_renderers.size()
