class_name TacticalHUD
extends PanelContainer

## Left panel: name, class/level, HP bar, AC, movement, conditions.

var name_label: Label
var class_label: Label
var hp_bar: ProgressBar
var hp_label: Label
var ac_label: Label
var move_label: Label
var conditions_label: Label


func _ready() -> void:
	# Position top-left
	set_anchors_preset(Control.PRESET_TOP_LEFT)
	position = Vector2(10, 10)
	custom_minimum_size = Vector2(200, 0)

	# Dark semi-transparent background
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.1, 0.1, 0.1, 0.8)
	style.corner_radius_top_left = 4
	style.corner_radius_top_right = 4
	style.corner_radius_bottom_left = 4
	style.corner_radius_bottom_right = 4
	style.content_margin_left = 8
	style.content_margin_right = 8
	style.content_margin_top = 6
	style.content_margin_bottom = 6
	add_theme_stylebox_override("panel", style)

	var vbox := VBoxContainer.new()
	vbox.add_theme_constant_override("separation", 4)
	add_child(vbox)

	name_label = Label.new()
	name_label.add_theme_color_override("font_color", Color.WHITE)
	vbox.add_child(name_label)

	class_label = Label.new()
	class_label.add_theme_color_override("font_color", Color.LIGHT_GRAY)
	vbox.add_child(class_label)

	# HP bar
	hp_bar = ProgressBar.new()
	hp_bar.custom_minimum_size = Vector2(180, 16)
	hp_bar.show_percentage = false
	vbox.add_child(hp_bar)

	hp_label = Label.new()
	hp_label.add_theme_color_override("font_color", Color.WHITE)
	vbox.add_child(hp_label)

	ac_label = Label.new()
	ac_label.add_theme_color_override("font_color", Color.LIGHT_BLUE)
	vbox.add_child(ac_label)

	move_label = Label.new()
	move_label.add_theme_color_override("font_color", Color.LIGHT_YELLOW)
	vbox.add_child(move_label)

	conditions_label = Label.new()
	conditions_label.add_theme_color_override("font_color", Color.ORANGE)
	conditions_label.autowrap_mode = TextServer.AUTOWRAP_WORD
	vbox.add_child(conditions_label)


func update_display(entity: TacticalEntity, movement_remaining: float = 0.0) -> void:
	if not entity or not entity.character_data:
		visible = false
		return
	visible = true

	var cd := entity.character_data

	name_label.text = entity.get_display_name()
	class_label.text = "%s %s Lv.%d" % [cd.get_race_name(), cd.get_class_name_str(), cd.level]

	# HP
	hp_bar.max_value = cd.max_hp
	hp_bar.value = cd.current_hp
	hp_label.text = "HP: %d / %d" % [cd.current_hp, cd.max_hp]

	# HP bar color
	var hp_pct := float(cd.current_hp) / float(cd.max_hp) if cd.max_hp > 0 else 0.0
	var bar_style := StyleBoxFlat.new()
	if hp_pct > 0.5:
		bar_style.bg_color = Color.GREEN
	elif hp_pct > 0.25:
		bar_style.bg_color = Color.YELLOW
	else:
		bar_style.bg_color = Color.RED
	hp_bar.add_theme_stylebox_override("fill", bar_style)

	ac_label.text = "AC: %d" % cd.base_ac
	move_label.text = "Move: %.0f / %d tiles" % [movement_remaining, cd.get_movement_tiles()]

	# Conditions
	if cd.conditions.size() > 0:
		var cond_names: Array[String] = []
		for c: CharacterData.Condition in cd.conditions:
			cond_names.append(CharacterData.Condition.keys()[c])
		conditions_label.text = "Conditions: " + ", ".join(cond_names)
		conditions_label.visible = true
	else:
		conditions_label.visible = false
