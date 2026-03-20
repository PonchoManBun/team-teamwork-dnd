class_name CharacterSheetPanel
extends PanelContainer

## Full-screen modal character sheet. Toggle with Shift+C.

var left_col: VBoxContainer
var right_col: VBoxContainer
var character_data: CharacterData


func _ready() -> void:
	set_anchors_preset(Control.PRESET_CENTER)
	custom_minimum_size = Vector2(500, 400)
	size = Vector2(500, 400)
	position = Vector2(-250, -200)

	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.08, 0.08, 0.12, 0.95)
	style.border_color = Color.GOLD
	style.border_width_left = 2
	style.border_width_right = 2
	style.border_width_top = 2
	style.border_width_bottom = 2
	style.corner_radius_top_left = 6
	style.corner_radius_top_right = 6
	style.corner_radius_bottom_left = 6
	style.corner_radius_bottom_right = 6
	style.content_margin_left = 16
	style.content_margin_right = 16
	style.content_margin_top = 12
	style.content_margin_bottom = 12
	add_theme_stylebox_override("panel", style)

	var hbox := HBoxContainer.new()
	hbox.add_theme_constant_override("separation", 24)
	add_child(hbox)

	left_col = VBoxContainer.new()
	left_col.add_theme_constant_override("separation", 4)
	left_col.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	hbox.add_child(left_col)

	right_col = VBoxContainer.new()
	right_col.add_theme_constant_override("separation", 4)
	right_col.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	hbox.add_child(right_col)


func show_character(cd: CharacterData) -> void:
	character_data = cd
	_rebuild()
	visible = true


func _rebuild() -> void:
	if not character_data:
		return

	# Clear columns
	for child in left_col.get_children():
		child.queue_free()
	for child in right_col.get_children():
		child.queue_free()

	var cd := character_data

	# Left column: Identity + Abilities + Saves
	_add_label(left_col, cd.character_name, Color.GOLD, 1)
	_add_label(left_col, "%s %s Level %d" % [cd.get_race_name(), cd.get_class_name_str(), cd.level], Color.LIGHT_GRAY)
	_add_label(left_col, "XP: %d" % cd.experience_points, Color.LIGHT_GRAY)
	_add_label(left_col, "")  # Spacer
	_add_label(left_col, "--- Ability Scores ---", Color.GOLD)

	var abilities := [
		["STR", CharacterData.Ability.STRENGTH],
		["DEX", CharacterData.Ability.DEXTERITY],
		["CON", CharacterData.Ability.CONSTITUTION],
		["INT", CharacterData.Ability.INTELLIGENCE],
		["WIS", CharacterData.Ability.WISDOM],
		["CHA", CharacterData.Ability.CHARISMA],
	]
	for ab in abilities:
		var score := cd.get_ability_score(ab[1])
		var mod := cd.get_modifier(ab[1])
		var prof := " [P]" if cd.is_proficient_in_saving_throw(ab[1]) else ""
		_add_label(left_col, "%s: %d (%+d)%s" % [ab[0], score, mod, prof], Color.WHITE)

	_add_label(left_col, "")
	@warning_ignore("integer_division")
	_add_label(left_col, "HP: %d / %d" % [cd.current_hp, cd.max_hp], Color.GREEN if cd.current_hp > cd.max_hp / 2 else Color.RED)
	_add_label(left_col, "AC: %d | Speed: %d ft" % [cd.base_ac, cd.speed_feet], Color.LIGHT_BLUE)
	_add_label(left_col, "Proficiency: +%d" % cd.get_proficiency_bonus(), Color.WHITE)

	# Right column: Skills + Features
	_add_label(right_col, "--- Skills ---", Color.GOLD)
	var skill_names := CharacterData.Skill.keys()
	for i in skill_names.size():
		var skill: CharacterData.Skill = i as CharacterData.Skill
		var ability: CharacterData.Ability = CharacterData.SKILL_ABILITIES[skill]
		var mod := cd.get_modifier(ability)
		var bonus := mod
		if cd.has_expertise_in_skill(skill):
			bonus += cd.get_proficiency_bonus() * 2
		elif cd.is_proficient_in_skill(skill):
			bonus += cd.get_proficiency_bonus()
		var prof_mark := ""
		if cd.has_expertise_in_skill(skill):
			prof_mark = " [E]"
		elif cd.is_proficient_in_skill(skill):
			prof_mark = " [P]"
		_add_label(right_col, "%s: %+d%s" % [skill_names[i].capitalize(), bonus, prof_mark],
			Color.WHITE if prof_mark == "" else Color.LIGHT_GREEN)

	_add_label(right_col, "")
	_add_label(right_col, "--- Features ---", Color.GOLD)
	for feature_name: String in cd.class_features:
		_add_label(right_col, feature_name, Color.LIGHT_CYAN)


func _add_label(parent: VBoxContainer, text: String, color: Color = Color.WHITE, _size_hint: int = 0) -> void:
	var label := Label.new()
	label.text = text
	label.add_theme_color_override("font_color", color)
	parent.add_child(label)
