class_name InitiativePanel
extends PanelContainer

## Top-center panel showing initiative order during combat.

var vbox: VBoxContainer
var title_label: Label
var entries_container: VBoxContainer


func _ready() -> void:
	set_anchors_preset(Control.PRESET_CENTER_TOP)
	position = Vector2(-100, 10)
	custom_minimum_size = Vector2(200, 0)

	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.1, 0.1, 0.15, 0.85)
	style.corner_radius_top_left = 4
	style.corner_radius_top_right = 4
	style.corner_radius_bottom_left = 4
	style.corner_radius_bottom_right = 4
	style.content_margin_left = 8
	style.content_margin_right = 8
	style.content_margin_top = 6
	style.content_margin_bottom = 6
	add_theme_stylebox_override("panel", style)

	vbox = VBoxContainer.new()
	vbox.add_theme_constant_override("separation", 2)
	add_child(vbox)

	title_label = Label.new()
	title_label.text = "Initiative"
	title_label.add_theme_color_override("font_color", Color.GOLD)
	title_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	vbox.add_child(title_label)

	var sep := HSeparator.new()
	vbox.add_child(sep)

	entries_container = VBoxContainer.new()
	entries_container.add_theme_constant_override("separation", 1)
	vbox.add_child(entries_container)


func update_initiative(combatants: Array, active_index: int) -> void:
	# Clear existing entries
	for child in entries_container.get_children():
		child.queue_free()

	for i in combatants.size():
		var state: CombatState = combatants[i]
		var entity: TacticalEntity = state.entity
		if not entity:
			continue

		var label := Label.new()
		var hp_str := ""
		if entity.character_data:
			hp_str = " (%d/%d)" % [entity.character_data.current_hp, entity.character_data.max_hp]
		label.text = "%d. %s%s" % [state.initiative, entity.get_display_name(), hp_str]

		if i == active_index:
			label.add_theme_color_override("font_color", Color.GOLD)
			label.text = "> " + label.text
		elif entity.is_player:
			label.add_theme_color_override("font_color", Color.CORNFLOWER_BLUE)
		elif entity.faction == TacticalEntity.Faction.ENEMY:
			label.add_theme_color_override("font_color", Color.INDIAN_RED)
		else:
			label.add_theme_color_override("font_color", Color.LIGHT_GRAY)

		entries_container.add_child(label)
