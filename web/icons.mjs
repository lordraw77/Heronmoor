// Extracts only the icons in use from the package (game-icons.net, CC BY 3.0).
import fs from 'node:fs'
const set = JSON.parse(fs.readFileSync('node_modules/@iconify-json/game-icons/icons.json'))
const map = {
  brenna: 'mounted-knight', tamsin: 'hood', aldric: 'cultist', nyx: 'wizard-face',
  zombie: 'shambling-zombie', skeleton: 'skeleton', giant_rat: 'rat', swarm_of_rats: 'rat', giant_frog: 'frog',
  giant_crab: 'crab', giant_toad: 'frog', wolf: 'wolf-head', dire_wolf: 'wolf-howl', bandit: 'bandit',
  bandit_captain: 'brute', ghoul: 'raise-zombie', ghast: 'raise-zombie', swarm_of_piranhas: 'piranha', specter: 'spectre',
  will_o_wisp: 'fairy-wand', shadow: 'ghost', animated_armor: 'spiked-armor', animated_flying_sword: 'broadsword',
  giant_spider: 'spider-alt', swarm_of_insects: 'insect-jaws', tough: 'brute', sea_hag: 'triton-head', crocodile: 'croc-jaws',
  ochre_jelly: 'jelly', mimic: 'mimic-chest', bellringer: 'ringing-bell',
  inn: 'beer-stein', pier: 'sailboat', graveyard: 'tombstone', mill: 'windmill', town_hall: 'ancient-columns', chapel: 'church',
  maud_hut: 'hut', rook_den: 'cave-entrance', dam: 'dam', old_harrow: 'drowning',
  tombstone: 'tombstone', barrel: 'barrel', table: 'table', block: 'stone-block', rock: 'rock', tree: 'pine-tree', reed: 'reed',
  log: 'log', anvil: 'anvil', candle: 'candle-light', shelf: 'bookshelf', pile: 'stone-pile', cart: 'old-wagon', crate: 'wooden-crate',
  attack: 'crossed-swords', shot: 'bow-arrow', move: 'boots', dash: 'sprint', disengage: 'running-ninja', shield: 'shield',
  end_turn: 'hourglass', dice: 'dice-twenty-faces-twenty', fire: 'fire', radiant: 'sun', magic: 'magic-swirl', heal: 'healing',
  potion: 'potion-ball', water: 'water-splash', sleep: 'night-sleep', night: 'moon', talk: 'speaker', book: 'open-book',
  scroll: 'scroll-unfurled', search: 'magnifying-glass', bell: 'ringing-bell', lantern: 'lantern-flame' }
const out = {}
for (const [k, v] of Object.entries(map)) {
  const icon = set.icons[v] || set.icons[set.aliases?.[v]?.parent]
  if (!icon) throw new Error('missing ' + v)
  out[k] = icon.body
}
fs.writeFileSync('src/icons.js', 'export default ' + JSON.stringify(out))
