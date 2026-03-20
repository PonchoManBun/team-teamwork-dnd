class_name Damage
extends RefCounted

## D&D 5e damage types.

enum Type {
	# Physical
	BLUDGEONING,
	PIERCING,
	SLASHING,
	# Elemental
	ACID,
	COLD,
	FIRE,
	LIGHTNING,
	THUNDER,
	# Magical
	FORCE,
	NECROTIC,
	POISON,
	PSYCHIC,
	RADIANT,
}

# Ammo types
enum AmmoType {
	NONE,
	ARROW,
	BOLT,
}

# Aliases for backward compatibility
const BLUNT := Type.BLUDGEONING
const PIERCE := Type.PIERCING
const SLASH := Type.SLASHING
const SAW := Type.SLASHING

static func type_to_string(type: Type) -> String:
	match type:
		Type.BLUDGEONING: return "bludgeoning"
		Type.PIERCING: return "piercing"
		Type.SLASHING: return "slashing"
		Type.ACID: return "acid"
		Type.COLD: return "cold"
		Type.FIRE: return "fire"
		Type.LIGHTNING: return "lightning"
		Type.THUNDER: return "thunder"
		Type.FORCE: return "force"
		Type.NECROTIC: return "necrotic"
		Type.POISON: return "poison"
		Type.PSYCHIC: return "psychic"
		Type.RADIANT: return "radiant"
	push_error("Invalid damage type: %s" % type)
	return "unknown"


static func string_to_type(s: String) -> Type:
	match s.to_lower():
		"bludgeoning", "blunt": return Type.BLUDGEONING
		"piercing", "pierce": return Type.PIERCING
		"slashing", "slash", "saw": return Type.SLASHING
		"acid": return Type.ACID
		"cold": return Type.COLD
		"fire": return Type.FIRE
		"lightning": return Type.LIGHTNING
		"thunder": return Type.THUNDER
		"force": return Type.FORCE
		"necrotic": return Type.NECROTIC
		"poison": return Type.POISON
		"psychic": return Type.PSYCHIC
		"radiant": return Type.RADIANT
	push_error("Invalid damage type string: %s" % s)
	return Type.BLUDGEONING


static func ammo_type_to_string(ammo_type: AmmoType) -> String:
	match ammo_type:
		AmmoType.NONE: return "none"
		AmmoType.ARROW: return "arrow"
		AmmoType.BOLT: return "bolt"
	push_error("Invalid ammo type: %s" % ammo_type)
	return "unknown"
