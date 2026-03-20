# dnd-dm vs team-teamwork-dnd Comparison

## Architecture

| Area | dnd-dm | team-teamwork-dnd |
|------|--------|-------------------|
| Client | Godot 4 — dumb renderer, receives JSON | Godot 4.4 — self-contained, no server dependency |
| Backend | Python/FastAPI orchestrator (all logic) | No backend. All logic in GDScript |
| LLM | Ollama (Llama 3.2) + Claude (Forge) | None |
| Game loop | HTTP round-trip per action | Local — camera/input handled in-engine |

dnd-dm splits brain (Python) from display (Godot). This project keeps everything in Godot with no orchestrator or LLM layer.

## World & Map

| Area | dnd-dm | team-teamwork-dnd |
|------|--------|-------------------|
| Map scope | Single-location dungeon/tavern | Full Sword Coast (2583x1640 mi) |
| Strategic view | None | 50x34 hex grid, 60 mi/hex |
| Tactical view | Roguelike grid (simple tiles) | 32x32 tile chunks, 2.5 ft/tile, procedural |
| Terrain types | Not detailed | 20 types with D&D 5e combat properties (cover, movement cost, hazards, HP) |
| Generation | Hardcoded test dungeon + LLM forge | Perlin noise + Whittaker biome classification + Sword Coast geographic data |
| Transitions | None mentioned | Smooth strategic-to-tactical zoom with cross-fade |
| Travel | Not implemented | D&D 5e travel paces, terrain-based times, A* pathfinding |

This project is far ahead on world/map systems. dnd-dm has no overworld — it focuses on room-scale encounters.

## Character System

| Area | dnd-dm | team-teamwork-dnd |
|------|--------|-------------------|
| Creation flow | 4-step UI (race, class, abilities, name) | Not built |
| Races | 9 playable | Not built |
| Classes | 12 playable | Not built |
| Abilities | Full 6-stat system with modifiers | Not built |
| Leveling | 1-20 with XP thresholds | Not built |
| Equipment slots | 10 slots with full equip/unequip | Not built |
| Inventory | Item list with weight tracking | Not built |

dnd-dm has a complete character system. This project has none yet.

## Combat & Rules

| Area | dnd-dm | team-teamwork-dnd |
|------|--------|-------------------|
| Dice engine | Full (d20, advantage/disadvantage, crits) | Not built |
| Attack rolls | d20 + mod + proficiency vs AC | Not built |
| Damage | Weapon dice + mod, crit doubles dice | Not built |
| Spellcasting | Spell DC, slots 1-9, cantrip scaling, 3 spell types | Not built |
| Saving throws | d20 + mod vs DC | Not built |
| Skill checks | 18 skills, proficiency, expertise | Not built |
| Conditions | 14 conditions tracked | Not built |
| Death saves | 3 success/fail tracking | Not built |
| HP/Rest | Hit dice, short/long rest healing | Not built |
| Combat mode | Initiative, round/turn tracking, action economy | Not built |
| Terrain combat | Not detailed | D&D 5e properties defined per tile (cover, obscurement, movement cost, hazards) but no combat to use them |

dnd-dm has a full rules engine. This project pre-defined terrain combat stats but has no combat system to consume them.

## NPCs & Interaction

| Area | dnd-dm | team-teamwork-dnd |
|------|--------|-------------------|
| NPC system | Per-NPC agent state, attitude tracking, freeform LLM conversation | Not built |
| Dialogue | LLM-driven, no menu trees | Not built |
| Social checks | Persuasion/Intimidation/Deception vs DC | Not built |
| Companions | Up to 4 party members with full sheets | Not built |

## UI/HUD

| Area | dnd-dm | team-teamwork-dnd |
|------|--------|-------------------|
| Main menu | Continue, Play, Quit | Not built |
| DM panel | Right-side narration, choices, free-text input | Not built |
| Character sheet | Full modal | Not built |
| Inventory UI | Interactive equip/drop/use | Not built |
| Combat log | Scrollable history | Not built |
| Debug overlay | Not mentioned | Built — FPS, coordinates, terrain, region, scale bar |

## Assets

| Area | dnd-dm | team-teamwork-dnd |
|------|--------|-------------------|
| Characters | Not detailed | 14 types with idle/attack animations (24x32, 32x48, 48x64) |
| Props | Not detailed | 150+ props with D&D 5e combat stats (cover, HP, obscurement) |
| Effects | Not detailed | 13 visual effects (vortexes, sparkles, spell areas) |
| Terrain art | Simple tiles | Multi-variant atlas (512x640, 4 variants + 12 transitions per type) |
| Asset pipeline | Not mentioned | Full Python pipeline (classify, crop, label, background removal) |

## Persistence

| Area | dnd-dm | team-teamwork-dnd |
|------|--------|-------------------|
| Save/Load | JSON serialization via Pydantic GameState model | Not built |
| Fallback | Template narration if LLM unavailable | N/A (no LLM dependency) |

## Summary: What to Port vs What Exists

**This project has that dnd-dm lacks:**
- Massive procedural world with Sword Coast geography
- Strategic hex map + tactical tile zoom
- D&D 5e terrain combat properties on every tile
- Overland travel with pathfinding
- Rich asset library (characters, props, effects)
- Asset processing pipeline

**dnd-dm has that this project lacks:**
- Character creation and progression
- Full D&D 5e rules engine (dice, combat, spells, saves, skills)
- NPC system with LLM-driven conversation
- Party/companion system
- Game UI (HUD, character sheet, inventory, combat log)
- Save/load persistence
- DM narration and contextual choices

**Key decision:** This project doesn't need dnd-dm's Python orchestrator or LLM layer — the architecture is different. But the rules logic (ability modifiers, attack rolls, damage, spells, conditions) and data models (character state, equipment slots, spell definitions) are directly portable to GDScript.
