class_name EntitySprite
extends Node2D

## Visual representation of a TacticalEntity on the tactical grid.
## Loads spritesheet from assets/characters/{key}/ and handles animations.

var sprite: AnimatedSprite2D
var sprite_key: String = ""
var cell_width: int = 32
var cell_height: int = 48
var _tween: Tween


func setup(key: String) -> void:
	sprite_key = key

	var base_path := "res://assets/characters/%s/" % key
	var json_path := base_path + "sprite_data.json"
	var sheet_path := base_path + "spritesheet.png"

	# Load sprite data
	var cell_size := Vector2i(32, 48)
	var _sheet_size := Vector2i(64, 48)
	var animations: Dictionary = {}

	if FileAccess.file_exists(json_path):
		var file := FileAccess.open(json_path, FileAccess.READ)
		var json := JSON.new()
		if json.parse(file.get_as_text()) == OK:
			var data: Dictionary = json.data
			if data.has("cell_size"):
				cell_size = Vector2i(data["cell_size"][0], data["cell_size"][1])
			if data.has("sheet_size"):
				_sheet_size = Vector2i(data["sheet_size"][0], data["sheet_size"][1])
			if data.has("animations"):
				animations = data["animations"]
	cell_width = cell_size.x
	cell_height = cell_size.y

	# Create AnimatedSprite2D
	sprite = AnimatedSprite2D.new()
	sprite.name = "Sprite"
	add_child(sprite)

	# Load texture
	var texture: Texture2D = null
	if ResourceLoader.exists(sheet_path):
		texture = load(sheet_path)

	if texture:
		var frames := SpriteFrames.new()
		# Parse animations from sprite_data
		if animations.size() > 0:
			for anim_name: String in animations:
				var anim_data: Dictionary = animations[anim_name]
				var row: int = anim_data.get("row", 0)
				var frame_count: int = anim_data.get("frames", 1)
				var fps: float = anim_data.get("fps", 4)
				if anim_name != "default":
					frames.add_animation(anim_name)
				frames.set_animation_speed(anim_name, fps)
				frames.set_animation_loop(anim_name, true)
				for f in frame_count:
					var atlas_tex := AtlasTexture.new()
					atlas_tex.atlas = texture
					atlas_tex.region = Rect2(
						f * cell_width, row * cell_height,
						cell_width, cell_height
					)
					frames.add_frame(anim_name, atlas_tex)
		else:
			# Single-frame fallback
			var atlas_tex := AtlasTexture.new()
			atlas_tex.atlas = texture
			atlas_tex.region = Rect2(0, 0, cell_width, cell_height)
			frames.add_frame("default", atlas_tex)

		sprite.sprite_frames = frames
		sprite.play("idle" if frames.has_animation("idle") else "default")
	else:
		# No texture — create a colored placeholder
		_create_placeholder()

	# Offset sprite so feet align with tile center
	sprite.offset.y = -(cell_height - WorldConstants.TILE_HEIGHT) / 2.0


func move_to(world_pixel: Vector2) -> void:
	if _tween:
		_tween.kill()
	_tween = create_tween()
	_tween.tween_property(self, "position", world_pixel, 0.15) \
		.set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)


func snap_to(world_pixel: Vector2) -> void:
	position = world_pixel


func play_attack() -> void:
	if sprite and sprite.sprite_frames and sprite.sprite_frames.has_animation("attack"):
		sprite.play("attack")
		await sprite.animation_finished
		sprite.play("idle" if sprite.sprite_frames.has_animation("idle") else "default")


func play_hit() -> void:
	# Flash red briefly
	modulate = Color.RED
	var tw := create_tween()
	tw.tween_property(self, "modulate", Color.WHITE, 0.3)


func play_death() -> void:
	var tw := create_tween()
	tw.tween_property(self, "modulate:a", 0.0, 0.5)
	tw.tween_callback(queue_free)


func _create_placeholder() -> void:
	# Draw a simple colored rect as placeholder
	sprite.queue_free()
	sprite = null
	var rect := ColorRect.new()
	rect.size = Vector2(WorldConstants.TILE_WIDTH - 2, WorldConstants.TILE_HEIGHT - 2)
	rect.position = -rect.size / 2.0
	rect.color = Color.CORNFLOWER_BLUE
	add_child(rect)
