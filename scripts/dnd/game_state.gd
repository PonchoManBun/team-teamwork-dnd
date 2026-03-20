class_name GameState
extends RefCounted

## Serializes player CharacterData + position + hex to JSON.

const SAVE_PATH := "user://save_game.json"


static func save(character_data: CharacterData, tile_pos: Vector2i, hex_coord: Vector2i) -> void:
	var data := {
		"version": 1,
		"character": {
			"name": character_data.character_name,
			"race": character_data.race,
			"class": character_data.dnd_class,
			"level": character_data.level,
			"xp": character_data.experience_points,
			"str": character_data.strength,
			"dex": character_data.dexterity,
			"con": character_data.constitution,
			"int": character_data.intelligence,
			"wis": character_data.wisdom,
			"cha": character_data.charisma,
			"max_hp": character_data.max_hp,
			"current_hp": character_data.current_hp,
			"base_ac": character_data.base_ac,
			"speed_feet": character_data.speed_feet,
			"action_surge_charges": character_data.action_surge_charges,
		},
		"position": {"x": tile_pos.x, "y": tile_pos.y},
		"hex": {"x": hex_coord.x, "y": hex_coord.y},
	}

	var json_str := JSON.stringify(data, "\t")
	var file := FileAccess.open(SAVE_PATH, FileAccess.WRITE)
	if file:
		file.store_string(json_str)
		print("[GameState] Saved to %s" % SAVE_PATH)


static func load_game() -> Dictionary:
	if not FileAccess.file_exists(SAVE_PATH):
		return {}

	var file := FileAccess.open(SAVE_PATH, FileAccess.READ)
	if not file:
		return {}

	var json := JSON.new()
	if json.parse(file.get_as_text()) != OK:
		push_error("Failed to parse save file")
		return {}

	var data: Dictionary = json.data

	# Reconstruct CharacterData
	var cd := CharacterData.new()
	var c: Dictionary = data.get("character", {})
	cd.character_name = c.get("name", "Unknown")
	cd.race = c.get("race", 0)
	cd.dnd_class = c.get("class", 0)
	cd.level = c.get("level", 1)
	cd.experience_points = c.get("xp", 0)
	cd.strength = c.get("str", 10)
	cd.dexterity = c.get("dex", 10)
	cd.constitution = c.get("con", 10)
	cd.intelligence = c.get("int", 10)
	cd.wisdom = c.get("wis", 10)
	cd.charisma = c.get("cha", 10)
	cd.max_hp = c.get("max_hp", 10)
	cd.current_hp = c.get("current_hp", 10)
	cd.base_ac = c.get("base_ac", 10)
	cd.speed_feet = c.get("speed_feet", 30)
	cd.action_surge_charges = c.get("action_surge_charges", 0)
	cd.initialize_class_features()

	var pos: Dictionary = data.get("position", {})
	var hex: Dictionary = data.get("hex", {})

	return {
		"character_data": cd,
		"tile_pos": Vector2i(pos.get("x", 0), pos.get("y", 0)),
		"hex_coord": Vector2i(hex.get("x", 0), hex.get("y", 0)),
	}


static func has_save() -> bool:
	return FileAccess.file_exists(SAVE_PATH)
