class_name CombatLog
extends PanelContainer

## Bottom-left scrollable combat log with color-coded messages.

enum Level { GREAT, GOOD, NORMAL, BAD, TERRIBLE }

const LEVEL_COLORS: Dictionary = {
	Level.GREAT: Color.GREEN,
	Level.GOOD: Color.CYAN,
	Level.NORMAL: Color.WHITE,
	Level.BAD: Color.YELLOW,
	Level.TERRIBLE: Color.RED,
}

var rich_label: RichTextLabel
var max_messages: int = 100
var message_count: int = 0


func _ready() -> void:
	# Position bottom-left
	set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	position = Vector2(10, -210)
	custom_minimum_size = Vector2(350, 200)
	size = Vector2(350, 200)

	var style := StyleBoxFlat.new()
	style.bg_color = Color(0.05, 0.05, 0.05, 0.75)
	style.corner_radius_top_left = 4
	style.corner_radius_top_right = 4
	style.corner_radius_bottom_left = 4
	style.corner_radius_bottom_right = 4
	style.content_margin_left = 6
	style.content_margin_right = 6
	style.content_margin_top = 4
	style.content_margin_bottom = 4
	add_theme_stylebox_override("panel", style)

	rich_label = RichTextLabel.new()
	rich_label.bbcode_enabled = true
	rich_label.scroll_following = true
	rich_label.set_anchors_preset(Control.PRESET_FULL_RECT)
	rich_label.add_theme_color_override("default_color", Color.WHITE)
	add_child(rich_label)


func add_message(text: String, level: Level = Level.NORMAL) -> void:
	var color: Color = LEVEL_COLORS.get(level, Color.WHITE)
	var hex_color := "#" + color.to_html(false)
	rich_label.append_text("[color=%s]%s[/color]\n" % [hex_color, text])
	message_count += 1

	# Trim old messages
	if message_count > max_messages:
		var full_text := rich_label.get_parsed_text()
		var newline_pos := full_text.find("\n")
		if newline_pos >= 0:
			rich_label.clear()
			rich_label.append_text(full_text.substr(newline_pos + 1))
			message_count -= 1


func clear_log() -> void:
	rich_label.clear()
	message_count = 0
