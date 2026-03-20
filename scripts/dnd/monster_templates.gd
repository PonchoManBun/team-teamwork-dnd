class_name MonsterTemplates
extends RefCounted

## Static dictionary of monster stat blocks. Factory method creates TacticalEntity.

const TEMPLATES: Dictionary = {
	"goblin": {
		"name": "Goblin",
		"sprite_key": "small_char_002803",
		"hp": 7, "ac": 15, "speed": 30,
		"str": 8, "dex": 14, "con": 10, "int": 10, "wis": 8, "cha": 8,
		"weapon_dice": 1, "weapon_sides": 6, "damage_type": "slashing",
		"weapon_ability": "dex",
		"xp": 50,
	},
	"wolf": {
		"name": "Wolf",
		"sprite_key": "small_char_002820",
		"hp": 11, "ac": 13, "speed": 40,
		"str": 12, "dex": 15, "con": 12, "int": 3, "wis": 12, "cha": 6,
		"weapon_dice": 2, "weapon_sides": 4, "damage_type": "piercing",
		"weapon_ability": "str",
		"xp": 50,
	},
	"skeleton": {
		"name": "Skeleton",
		"sprite_key": "small_char_002830",
		"hp": 13, "ac": 13, "speed": 30,
		"str": 10, "dex": 14, "con": 15, "int": 6, "wis": 8, "cha": 5,
		"weapon_dice": 1, "weapon_sides": 6, "damage_type": "slashing",
		"weapon_ability": "dex",
		"xp": 50,
	},
	"ogre": {
		"name": "Ogre",
		"sprite_key": "ogre",
		"hp": 59, "ac": 11, "speed": 40,
		"str": 19, "dex": 8, "con": 16, "int": 5, "wis": 7, "cha": 7,
		"weapon_dice": 2, "weapon_sides": 8, "damage_type": "bludgeoning",
		"weapon_ability": "str",
		"xp": 450,
	},
}

# Terrain-based encounter tables
const ENCOUNTER_TABLES: Dictionary = {
	# TileType enum values -> arrays of [monster_slug, weight]
	"forest": [["goblin", 3], ["wolf", 3], ["skeleton", 1]],
	"plains": [["wolf", 3], ["goblin", 2], ["skeleton", 1]],
	"mountain": [["ogre", 1], ["skeleton", 2], ["goblin", 2]],
	"swamp": [["skeleton", 3], ["goblin", 2]],
	"default": [["goblin", 2], ["wolf", 2], ["skeleton", 2]],
}


static func create_entity(slug: String) -> TacticalEntity:
	if not TEMPLATES.has(slug):
		push_error("Unknown monster template: %s" % slug)
		return null

	var t: Dictionary = TEMPLATES[slug]

	var cd := CharacterData.new()
	cd.character_name = t["name"]
	cd.race = CharacterData.Race.HUMAN  # Generic
	cd.dnd_class = CharacterData.DndClass.FIGHTER  # Generic
	cd.level = 1
	cd.strength = t["str"]
	cd.dexterity = t["dex"]
	cd.constitution = t["con"]
	cd.intelligence = t["int"]
	cd.wisdom = t["wis"]
	cd.charisma = t["cha"]
	cd.max_hp = t["hp"]
	cd.current_hp = t["hp"]
	cd.base_ac = t["ac"]
	cd.speed_feet = t["speed"]

	var entity := TacticalEntity.new()
	entity.character_data = cd
	entity.is_player = false
	entity.faction = TacticalEntity.Faction.ENEMY
	entity.sprite_key = t["sprite_key"]
	entity.display_name = t["name"]
	entity.weapon_dice = t["weapon_dice"]
	entity.weapon_sides = t["weapon_sides"]
	entity.weapon_damage_type = Damage.string_to_type(t["damage_type"])
	if t["weapon_ability"] == "dex":
		entity.weapon_ability = CharacterData.Ability.DEXTERITY
	else:
		entity.weapon_ability = CharacterData.Ability.STRENGTH

	return entity


static func get_xp(slug: String) -> int:
	if TEMPLATES.has(slug):
		return TEMPLATES[slug].get("xp", 0)
	return 0


static func get_encounter_table(terrain_name: String) -> Array:
	var key := terrain_name.to_lower()
	# Map tile type names to encounter table keys
	if key.contains("forest"):
		return ENCOUNTER_TABLES["forest"]
	elif key.contains("grass") or key.contains("dirt") or key.contains("farmland"):
		return ENCOUNTER_TABLES["plains"]
	elif key.contains("mountain") or key.contains("stone") or key.contains("rubble"):
		return ENCOUNTER_TABLES["mountain"]
	elif key.contains("swamp") or key.contains("mud"):
		return ENCOUNTER_TABLES["swamp"]
	return ENCOUNTER_TABLES["default"]
