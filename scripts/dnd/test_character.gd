class_name TestCharacter
extends RefCounted

## Factory for creating test characters.

static func create_fighter() -> CharacterData:
	var c := CharacterData.new()
	c.character_name = "Aldric Stoneblade"
	c.race = CharacterData.Race.HUMAN
	c.dnd_class = CharacterData.DndClass.FIGHTER
	c.level = 3

	# Ability scores (standard array + human bonuses)
	c.strength = 16    # 15 + 1 Human
	c.dexterity = 14   # 13 + 1 Human
	c.constitution = 14 # 13 + 1 Human
	c.intelligence = 11 # 10 + 1 Human
	c.wisdom = 13      # 12 + 1 Human
	c.charisma = 9     # 8 + 1 Human

	# HP: level 1 = 10 + 2(CON) = 12, levels 2-3 = 6+2 = 8 each = 28
	c.max_hp = c.get_max_hp_for_level()
	c.current_hp = c.max_hp
	c.hit_dice_remaining = c.level

	# AC: Chain mail (16) + shield (+2) = 18
	c.base_ac = 18
	c.speed_feet = 30

	# Proficiencies
	c.saving_throw_proficiencies = [
		CharacterData.Ability.STRENGTH,
		CharacterData.Ability.CONSTITUTION,
	]
	c.skill_proficiencies = [
		CharacterData.Skill.ATHLETICS,
		CharacterData.Skill.PERCEPTION,
	]
	c.armor_proficiencies = [
		CharacterData.ArmorCategory.LIGHT,
		CharacterData.ArmorCategory.MEDIUM,
		CharacterData.ArmorCategory.HEAVY,
		CharacterData.ArmorCategory.SHIELDS,
	]

	# Initialize class features (Fighting Style, Second Wind, Action Surge, Martial Archetype)
	c.initialize_class_features()

	return c
