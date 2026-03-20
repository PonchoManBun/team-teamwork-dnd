# dnd-dm Engine Reference

## Architecture

Three-layer system running on a single Jetson Orin Nano:

- **Godot 4 Client** — Dumb renderer. Reads JSON, displays pixels, sends player actions via HTTP.
- **Python/FastAPI Orchestrator** — All game logic. Routes: `/action`, `/character`, `/npc`, `/srd`, `/state`.
- **LLM Layer** — Ollama (Llama 3.2 3B) for narration/choices, Claude for content generation (Forge Mode).

Game loop: Player input → POST /action → load state → apply rules → build LLM prompt → generate narration + choices → update state → return JSON → Godot renders.

## UX Flow

**Main Menu:** Continue (if save exists), Play, Quit.

**Character Creation (4 steps, built in code):**
1. Race (9: Human, Elf, Dwarf, Halfling, Half-Orc, Gnome, Dragonborn, Half-Elf, Tiefling)
2. Class (12: Fighter, Wizard, Rogue, Cleric, Ranger, Paladin, Barbarian, Bard, Druid, Monk, Sorcerer, Warlock)
3. Roll abilities (STR/DEX/CON/INT/WIS/CHA) with reroll
4. Name and confirm

**DM Archetype Selection:** Storyteller, Taskmaster, Trickster, Historian, Guide — affects prompt templates and difficulty.

**In-Game HUD:**
- DM Panel (right, 27% width): narration, contextual choices, free-text input, dice history, combat log
- Initiative tracker (top center) for combat
- Character sheet and inventory modals (hotkey access)
- Equipment slots: Head, Body, Cloak, Gloves, Boots, Ring x2, Amulet, Main/Off Hand, Belt

**Player Actions:** Move, Attack, Cast Spell, Use Item, Interact, Rest, Speak, Look, Custom (freeform text adjudicated by LLM).

## Rules Engine

Pure functions in `/orchestrator/engine/rules.py` — no state mutation.

**Core Mechanics:**
- d20 + modifier vs target. Nat 1 always fails, nat 20 always hits.
- Advantage/disadvantage: roll 2d20 take higher/lower; they cancel out.
- Ability modifier: `(score - 10) // 2`
- Proficiency bonus: `2 + (level - 1) // 4`

**Combat:** Attack roll = d20 + ability mod + proficiency (if proficient) vs AC. Damage = weapon dice + ability mod. Critical = double weapon dice only. Minimum damage 0.

**Spellcasting:** Spell DC = 8 + casting mod + proficiency. Three spell types: attack roll vs AC, saving throw (half on success), auto-hit. Cantrips scale with level, cost no slots. Slots tracked per level 1-9.

**Saving Throws:** d20 + ability mod (+ proficiency if proficient) vs DC.

**Skill Checks:** d20 + ability mod + proficiency + expertise (if applicable). 18 skills mapped to 6 abilities.

**HP:** Hit die + CON mod per level. Short rest: spend hit dice to heal. Long rest: restore all HP, hit dice, and spell slots. Death saves at 0 HP (3 successes stabilize, 3 failures = death).

**Conditions:** 14 tracked (Blinded, Charmed, Deafened, Frightened, Grappled, Incapacitated, Invisible, Paralyzed, Petrified, Poisoned, Prone, Restrained, Stunned, Unconscious).

**Party:** Up to 4 members. Companions recruited via social checks, have full character sheets, independent XP.

## NPC System

Per-NPC agent state: attitude (Friendly/Indifferent/Hostile), conversation mode, interaction count, deception timer. Conversation is freeform via LLM — no menu trees. Mode detected from player message keywords (chatting, requesting help, trading, recruiting). Skill checks (Persuasion/Intimidation/Deception) roll vs NPC DC to shift attitude.

Three default NPCs: Marta (barkeep, rumors), Old Tom (retired adventurer, monster lore), Elara the Quiet (traveler, arcane knowledge, quest hooks).

## State & Persistence

GameState model (Pydantic): character, location, narrative (archetype, history, turn number), combat (combatants, initiative, round), inventory, equipment, NPC states. Serialized to JSON in `game_state/` directory.

**Fallback handling:** If Ollama unavailable, template-based narration and canned choices keep the game running.

## Modes

- **Exploration:** Turn-based roguelike grid movement. NPCs/monsters act in sequence.
- **Combat:** Tactical D&D 5e. Initiative rolled, round/turn tracking. Movement + Action + Bonus Action + Reaction per turn. Ends when enemies dead or party flees.
