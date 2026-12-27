# Specifications · Heronmoor 1.0

Status as of 25 December 2026. Replaces the "Development specifications" sheet (written under the name Locandiere).

## Scope
- **In:** installable web app (PWA), 1-4 players plus companions, Italian and English, 4 difficulty levels,
  the complete "The Drowned Bell", tactical maps and animations, optional model narration,
  autosave, self-hosting, public AGPL-3.0 code.
- **Out:** voice, adventure editor, other worlds, payments, generated images.

## Requirements
| Id | Requirement | Accepted when | Status |
|---|---|---|---|
| R01 | New campaign: adventure, difficulty, language | The campaign pins id and version | Done (one adventure only) |
| R02 | Guided character creation | A newcomer finishes without typing numbers | Done: name, equipment and background (classes and party are fixed) |
| R03 | Suggested actions and free text | Text becomes a command or a question | Done with a model, to be tried with a real one |
| R04 | Player's roll | Resolves only once, even on double click | Done |
| R05 | Hidden rolls | No response contains them | Done |
| R06 | 5e (2024) combat | Initiative, criticals, death saves, conditions, spells of the 4 classes | Done |
| R07 | Difficulty | Changes encounters, tactics, aids and supplies | Done |
| R08 | Exploration | Days, actions, places, clues, trust, quests, puzzles, endings | Done |
| R09 | NPCs | Attitude, goal, secret; reveal only what is allowed | Free dialogue with a model; dialogue has no game effects |
| R10 | Online party | Ordered turns; an absent player becomes a companion | Done: invitation link, turns, the host hands absent players to the companion |
| R11 | Final actions | Reloading brings nothing back | Done |
| R12 | Languages | No missing text in IT and EN | Done |
| R13 | Phone, tablet, PC | Same features from 360 px up | Done, to be tried on real devices |
| R14-R18 | Rumours, variable stocking, wandering monsters, morale, alarm | Defined in the adventure package | Done |
| R19 | Party control | Chosen per game: the whole party or only your own | Done |
| R20 | Tactical grid | 1 square = 1.5 m, movement, obstacles, ranges, line of sight, areas | Done |
| R21 | Self-hosting | `docker compose up` with password; backup and restore documented | Written, to be tried with Docker |
| R22 | Personal accounts | Each player sees only their own games | Done, off by default; single sign-on to be tried with a real provider |

## Grid: rules and simplifications
Water and rubble cost double, diagonals cost 1. Opportunity attacks, Dash, Disengage, Cunning Action.
Ranged disadvantage with an adjacent enemy. No cover or large creatures; Sleep affects enemies only;
thrown weapons never run out.

## Non-functional goals (to be measured)
Engine under 300 ms; first narrated text within 3 s; 10 campaigns active at once; keys only on the server.

## Balance
100 campaigns per difficulty with a simulated player, party survival: easy 100%, normal ~86%,
hard ~73%, expert ~44%.
