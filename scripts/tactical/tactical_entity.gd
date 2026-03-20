class_name TacticalEntity
extends RefCounted

## Data model for an entity on the tactical grid.

enum Faction { PLAYER, ALLY, NEUTRAL, ENEMY }

var tile_pos: Vector2i = Vector2i.ZERO
var character_data: CharacterData
var is_player: bool = false
var faction: Faction = Faction.NEUTRAL
var sprite_key: String = ""  # Maps to assets/characters/{key}/
var display_name: String = ""

# Weapon stats (defaults: longsword)
var weapon_dice: int = 1
var weapon_sides: int = 8
var weapon_damage_type: Damage.Type = Damage.Type.SLASHING
var weapon_ability: CharacterData.Ability = CharacterData.Ability.STRENGTH


func take_damage(amount: int) -> void:
	if not character_data:
		return
	# Absorb with temp HP first
	if character_data.temp_hp > 0:
		var absorbed := mini(amount, character_data.temp_hp)
		character_data.temp_hp -= absorbed
		amount -= absorbed
	character_data.current_hp = maxi(0, character_data.current_hp - amount)


func heal(amount: int) -> void:
	if not character_data:
		return
	character_data.current_hp = mini(character_data.max_hp, character_data.current_hp + amount)


func is_alive() -> bool:
	if not character_data:
		return false
	return character_data.current_hp > 0


func is_adjacent_to(other: TacticalEntity) -> bool:
	var diff := (other.tile_pos - tile_pos).abs()
	return diff.x <= 1 and diff.y <= 1 and diff != Vector2i.ZERO


func get_display_name() -> String:
	if display_name != "":
		return display_name
	if character_data:
		return character_data.character_name
	return "Unknown"
