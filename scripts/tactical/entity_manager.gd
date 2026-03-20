class_name EntityManager
extends Node2D

## Manages entity + sprite pairs on the tactical grid.

var entities: Array[TacticalEntity] = []
var sprites: Dictionary = {}  # TacticalEntity -> EntitySprite
var player_entity: TacticalEntity


func spawn_entity(entity: TacticalEntity) -> EntitySprite:
	entities.append(entity)

	var spr := EntitySprite.new()
	spr.name = entity.get_display_name()
	add_child(spr)
	spr.setup(entity.sprite_key)

	var world_pixel := _tile_to_pixel(entity.tile_pos)
	spr.snap_to(world_pixel)

	sprites[entity] = spr

	if entity.is_player:
		player_entity = entity

	return spr


func spawn_player(char_data: CharacterData, tile_pos: Vector2i, sprite_key: String = "human_fighter") -> TacticalEntity:
	var entity := TacticalEntity.new()
	entity.character_data = char_data
	entity.tile_pos = tile_pos
	entity.is_player = true
	entity.faction = TacticalEntity.Faction.PLAYER
	entity.sprite_key = sprite_key
	entity.display_name = char_data.character_name
	# Longsword defaults
	entity.weapon_dice = 1
	entity.weapon_sides = 8
	entity.weapon_damage_type = Damage.Type.SLASHING

	spawn_entity(entity)
	return entity


func spawn_monster(entity: TacticalEntity) -> EntitySprite:
	return spawn_entity(entity)


func get_entity_at(tile_pos: Vector2i) -> TacticalEntity:
	for entity in entities:
		if entity.tile_pos == tile_pos:
			return entity
	return null


func get_sprite(entity: TacticalEntity) -> EntitySprite:
	return sprites.get(entity)


func move_entity(entity: TacticalEntity, new_pos: Vector2i) -> void:
	entity.tile_pos = new_pos
	var spr: EntitySprite = sprites.get(entity)
	if spr:
		spr.move_to(_tile_to_pixel(new_pos))


func remove_entity(entity: TacticalEntity) -> void:
	entities.erase(entity)
	var spr: EntitySprite = sprites.get(entity)
	if spr:
		sprites.erase(entity)
		spr.play_death()
	if entity == player_entity:
		player_entity = null


func get_enemies() -> Array[TacticalEntity]:
	var result: Array[TacticalEntity] = []
	for entity in entities:
		if entity.faction == TacticalEntity.Faction.ENEMY:
			result.append(entity)
	return result


func clear_all() -> void:
	for spr: EntitySprite in sprites.values():
		spr.queue_free()
	sprites.clear()
	entities.clear()
	player_entity = null


func _tile_to_pixel(tile_pos: Vector2i) -> Vector2:
	return Vector2(
		tile_pos.x * WorldConstants.TILE_WIDTH + WorldConstants.TILE_WIDTH / 2.0,
		tile_pos.y * WorldConstants.TILE_HEIGHT + WorldConstants.TILE_HEIGHT / 2.0
	)
