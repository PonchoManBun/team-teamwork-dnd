class_name ActionHotbar
extends HBoxContainer

## Bottom-center action bar during combat. Keys 1-6.

var buttons: Array[Button] = []

const ACTIONS: Array[Dictionary] = [
	{"key": "1", "label": "Attack", "color": Color.INDIAN_RED},
	{"key": "2", "label": "Second Wind", "color": Color.GREEN},
	{"key": "3", "label": "Action Surge", "color": Color.GOLD},
	{"key": "4", "label": "Dash", "color": Color.LIGHT_BLUE},
	{"key": "5", "label": "Dodge", "color": Color.LIGHT_GRAY},
	{"key": "6", "label": "End Turn", "color": Color.DIM_GRAY},
]


func _ready() -> void:
	set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	position = Vector2(-240, -50)
	add_theme_constant_override("separation", 4)

	for action in ACTIONS:
		var btn := Button.new()
		btn.text = "[%s] %s" % [action["key"], action["label"]]
		btn.custom_minimum_size = Vector2(76, 32)
		btn.focus_mode = Control.FOCUS_NONE

		var style := StyleBoxFlat.new()
		style.bg_color = Color(0.15, 0.15, 0.2, 0.9)
		style.border_color = action["color"]
		style.border_width_left = 1
		style.border_width_right = 1
		style.border_width_top = 1
		style.border_width_bottom = 2
		style.corner_radius_top_left = 3
		style.corner_radius_top_right = 3
		style.corner_radius_bottom_left = 3
		style.corner_radius_bottom_right = 3
		style.content_margin_left = 4
		style.content_margin_right = 4
		btn.add_theme_stylebox_override("normal", style)

		add_child(btn)
		buttons.append(btn)
