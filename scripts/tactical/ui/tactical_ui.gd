class_name TacticalUI
extends CanvasLayer

## Master UI container for tactical mode.
## Creates all UI children in code (no .tscn).

var hud: TacticalHUD
var combat_log: CombatLog
var initiative_panel: InitiativePanel
var character_sheet: CharacterSheetPanel
var action_hotbar: ActionHotbar


func _ready() -> void:
	layer = 10
	name = "TacticalUI"

	hud = TacticalHUD.new()
	add_child(hud)

	combat_log = CombatLog.new()
	add_child(combat_log)

	initiative_panel = InitiativePanel.new()
	add_child(initiative_panel)
	initiative_panel.visible = false

	character_sheet = CharacterSheetPanel.new()
	add_child(character_sheet)
	character_sheet.visible = false

	action_hotbar = ActionHotbar.new()
	add_child(action_hotbar)
	action_hotbar.visible = false


func show_ui() -> void:
	visible = true


func hide_ui() -> void:
	visible = false
	character_sheet.visible = false


func show_combat_ui() -> void:
	initiative_panel.visible = true
	action_hotbar.visible = true


func hide_combat_ui() -> void:
	initiative_panel.visible = false
	action_hotbar.visible = false


func update_hud(entity: TacticalEntity, movement_remaining: float = 0.0) -> void:
	hud.update_display(entity, movement_remaining)


func _unhandled_input(event: InputEvent) -> void:
	if not visible:
		return
	if event is InputEventKey and event.is_pressed():
		var key := (event as InputEventKey).keycode
		if key == KEY_C and Input.is_key_pressed(KEY_SHIFT):
			character_sheet.visible = not character_sheet.visible
			get_viewport().set_input_as_handled()
