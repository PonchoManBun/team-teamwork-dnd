class_name TileState
extends RefCounted

var tile_type: WorldConstants.TileType
var current_hp: int
var max_hp: int
var is_modified: bool = false
var metadata: Dictionary = {}

# D&D 5e combat properties (cached from WorldConstants on creation)
var movement_cost: float
var cover_bonus: int       # 0=none, 2=half, 5=three-quarters
var obscurement: int       # 0=none, 1=light, 2=heavy
var is_traversable: bool
var is_aquatic: bool
var hazard: String

func _init(type: WorldConstants.TileType) -> void:
	tile_type = type
	var props: Array = WorldConstants.TILE_PROPERTIES[type]
	max_hp = props[WorldConstants.PROP_MAX_HP]
	current_hp = max_hp
	movement_cost = props[WorldConstants.PROP_MOVEMENT_COST]
	cover_bonus = props[WorldConstants.PROP_COVER_BONUS]
	obscurement = props[WorldConstants.PROP_OBSCUREMENT]
	is_traversable = props[WorldConstants.PROP_TRAVERSABLE]
	is_aquatic = props[WorldConstants.PROP_AQUATIC]
	hazard = props[WorldConstants.PROP_HAZARD]

func damage(amount: int) -> bool:
	if max_hp <= 0:
		return false  # Unbreakable
	current_hp = maxi(0, current_hp - amount)
	is_modified = true
	return current_hp <= 0  # Returns true if destroyed

func get_hp_ratio() -> float:
	if max_hp <= 0:
		return 1.0
	return float(current_hp) / float(max_hp)

func is_difficult_terrain() -> bool:
	return movement_cost > 1.0

func has_cover() -> bool:
	return cover_bonus > 0

func get_cover_name() -> String:
	match cover_bonus:
		2: return "Half"
		5: return "Three-Quarters"
		_: return "None"

func is_obscured() -> bool:
	return obscurement > 0

func get_obscurement_name() -> String:
	match obscurement:
		1: return "Lightly Obscured"
		2: return "Heavily Obscured"
		_: return "Clear"

func has_hazard() -> bool:
	return hazard != "none"
