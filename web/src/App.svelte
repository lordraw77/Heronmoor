<script>
  import Board from './Board.svelte'
  import Village from './Village.svelte'
  import Icon from './Icon.svelte'
  import Login from './Login.svelte'
  import { cone, dist } from './grid.js'

  const TXT = {
    it: { new: 'Nuova partita', resume: 'Riprendi', diff: 'Difficoltà', who: 'Chi comandi?', all: 'Tutto il gruppo', one: 'Solo il mio personaggio', start: 'Comincia',
          roll: 'Tira il d20', journal: 'Diario', clues: 'Indizi', day: 'Giorno', act: 'Atto', act_left: 'azioni', act_one: 'azione', trust: 'fiducia', move: 'movimento',
          confirm: 'Tocca ancora per confermare', friends: 'Attenzione: colpisce anche gli alleati', menu: 'Menu', ok: 'Successo', ko: 'Fallimento', miss: 'mancato', tap: 'Tocca una casella per muoverti o un bersaglio', you: 'Tocca a', slots: 'slot', next: 'Continua', skip: 'Salta',
          name: 'Nome', customise: 'Tocca un personaggio per personalizzarlo', hp: 'PF', ac: 'CA', melee: 'Danni', ranged: 'A distanza', gm: 'Game Master', to: 'Parli con', say: 'Scrivi cosa fai, chiedi o dici…', send: 'Invia', you_say: 'Tu', doit: 'Fallo', thinking: 'Sto pensando…', logout: 'Esci', online: 'Online con altri', yours: 'Il tuo personaggio', table: 'Tavolo', invite: 'Crea il link di invito', copy: 'Manda questo link a chi vuoi invitare:', free: 'Compagno', release: 'Passa al compagno', leave_seat: 'Lascia il posto', join: 'Scegli il tuo personaggio', back: 'Torna alla partita', waiting: 'Tocca a', software: 'Software libero', icons: 'Icone', rules: 'Regole', source: 'codice sorgente' },
    en: { new: 'New game', resume: 'Resume', diff: 'Difficulty', who: 'Who do you command?', all: 'The whole party', one: 'Only my character', start: 'Start',
          roll: 'Roll the d20', journal: 'Journal', clues: 'Clues', day: 'Day', act: 'Act', act_left: 'actions', act_one: 'action', trust: 'trust', move: 'movement',
          confirm: 'Tap again to confirm', friends: 'Careful: allies are hit too', menu: 'Menu', ok: 'Success', ko: 'Failure', miss: 'miss', tap: 'Tap a square to move or a target', you: 'Turn:', slots: 'slots', next: 'Continue', skip: 'Skip',
          name: 'Name', customise: 'Tap a character to customise it', hp: 'HP', ac: 'AC', melee: 'Damage', ranged: 'Ranged', gm: 'Game Master', to: 'Talking to', say: 'Write what you do, ask or say…', send: 'Send', you_say: 'You', doit: 'Do it', thinking: 'Thinking…', logout: 'Sign out', online: 'Online with others', yours: 'Your character', table: 'Table', invite: 'Create the invitation link', copy: 'Send this link to whoever you want to invite:', free: 'Companion', release: 'Hand to the companion', leave_seat: 'Leave the seat', join: 'Choose your character', back: 'Back to the game', waiting: 'Waiting for', software: 'Free software', icons: 'Icons', rules: 'Rules', source: 'source code' },
  }
  const COLORS = { fire_bolt: '#ff8a2a', sacred_flame: '#ffe27a', guiding_bolt: '#fff1b0', magic_missile: '#c38bff', burning_hands: '#ff6a1f',
                   sleep: '#7fb2ff', cure_wounds: '#7ee08a', healing_word: '#7ee08a', bless: '#ffd766', shield: '#7fd4ff', web: '#e8e8e8', toll: '#b9a35a', death_glare: '#d14bd1' }

  let lang = $state(localStorage.getItem('lang') || 'it')
  let T = $derived(TXT[lang])
  const loginFailed = new URLSearchParams(location.search).get('login') === 'failed'
  let me = $state(null)
  const params = new URLSearchParams(location.search)
  if (params.get('join')) localStorage.setItem('join', params.get('join'))    // survives signing in, also via SSO
  let joining = $state(null), inviteLink = $state('')
  let meta = $state(null), view = $state(null), board = $state(null)
  let log = $state([]), story = $state([]), busy = $state(false), error = $state('')
  let selected = $state(null), preview = $state([]), pendingTarget = $state(null)
  let dice = $state(null), banner = $state(''), fast = $state(false), sheet = $state(false)
  let fx = $state({ shake: null, lunge: null, shots: [], rings: [], floats: [], areas: [] })
  let diff = $state('normal'), control = $state('all'), hero = $state('brenna')
  let build = $state({})
  let words = $state(''), listener = $state(''), proposal = $state(null), thinking = $state(false)
  let key = 0

  const wait = ms => new Promise(r => setTimeout(r, fast ? ms / 3 : ms))
  async function api(path, body) {
    const sep = path.includes('?') ? '&' : '?'
    const res = await fetch(`/api/${path}${sep}lang=${lang}`, body ? { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) } : undefined)
    if (res.status === 401 && me?.accounts && !path.startsWith('auth/')) { me.user = null; view = null; meta = null }
    if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || res.statusText)
    return res.json()
  }
  async function home() {
    view = null; board = null
    me = await api('me')
    meta = me.accounts && !me.user ? null : await api('meta')
    const token = me.user && localStorage.getItem('join')
    if (token) {
      try { joining = { token, ...await api(`join/${token}`) } }
      catch (e) { error = e.message; localStorage.removeItem('join') }
      if (joining?.seated) await enter()
    }
  }
  async function enter() {
    const id = joining.id
    joining = null; localStorage.removeItem('join'); history.replaceState(null, '', '/')
    await open(id)
  }
  async function sit(hero) {
    error = ''
    try { await api(`join/${joining.token}`, { hero }); await enter() }
    catch (e) { error = e.message; joining = { token: joining.token, ...await api(`join/${joining.token}`) } }
  }
  async function invite() {
    try { inviteLink = `${location.origin}/?join=${(await api(`games/${view.id}/invite`, {})).token}` }
    catch (e) { error = e.message }
  }
  async function release(hero) {
    try { await api(`games/${view.id}/release`, { hero }) }
    catch (e) { error = e.message }
  }
  async function signIn(action, body) { await api(`auth/${action}`, body); history.replaceState(null, '', '/'); await home() }
  async function signOut() { await api('auth/logout', {}); localStorage.removeItem('game'); await home() }
  async function open(id) {
    const r = await api(`games/${id}`)
    view = r.view; board = r.view.fight; log = r.log; story = r.log.slice(-4); proposal = null; listener = ''; inviteLink = ''
    localStorage.setItem('game', id)
  }
  const picked = (cid, step) => build[cid]?.[step.id] || step.options[0].id
  const choice = (cid, key, value) => build[cid] = { ...build[cid], [key]: value }
  let sheetStats = $derived.by(() => {
    const base = meta?.party.find(h => h.id === hero)
    if (!base) return null
    const out = { ...base }
    for (const step of meta.creation[hero] || []) {
      const set = step.options.find(o => o.id === picked(hero, step)).set
      Object.assign(out, set, set.ranged ? { ranged: set.ranged.dmg } : {})
    }
    return out
  })
  async function start() {
    const chosen = control === 'one' ? (build[hero] ? { [hero]: build[hero] } : {}) : build
    error = ''
    let r
    try { r = await api('games', { difficulty: diff, control, hero: control === 'all' ? null : hero, build: chosen }) }
    catch (e) { error = e.message; return }
    await open(r.id); story = [meta.premise]; log = [meta.premise]
  }
  function setLang(l) { lang = l; localStorage.setItem('lang', l); view ? open(view.id) : home() }
  home().then(() => { const id = localStorage.getItem('game'); if (!view && !joining && id && id === meta?.latest) open(id).catch(() => {}) })

  // ---- online party: ask for what the others did -----------------------------
  let polling = false
  async function poll() {
    if (!view?.table || busy || polling) return
    polling = true
    const id = view.id, seq = view.seq
    try {
      const r = await api(`games/${id}/updates?after=${seq}`)
      if (r.view && view?.id === id && view.seq === seq && !busy) {
        busy = true
        try { story = []; await play(r.events, null); view = r.view; board = r.view.fight }
        finally { busy = false }
      }
    } catch { /* the next round tries again */ }
    polling = false
  }
  $effect(() => { const timer = setInterval(poll, 2000); return () => clearInterval(timer) })

  // ---- commands -----------------------------------------------------------
  let acts = $derived(view && !busy ? view.actions : [])
  let moves = $derived(acts.filter(a => a.cmd.type === 'move').map(a => a.cmd.to))
  const groupKey = c => [c.type, c.spell, c.item, c.ranged].filter(Boolean).join(':')
  let bar = $derived.by(() => {
    const out = new Map()
    for (const a of acts) {
      if (a.cmd.type === 'move' || view.phase !== 'fight') continue
      const k = groupKey(a.cmd)
      if (!out.has(k)) out.set(k, { key: k, label: a.label, list: [] })
      out.get(k).list.push(a)
    }
    return [...out.values()]
  })
  // the readied action: tapping an enemy uses this one
  let group = $derived(bar.find(g => g.key === selected)
    || ['cast:fire_bolt', 'attack', 'attack:true', 'cast:sacred_flame'].map(k => (view?.actor === 'nyx' || !k.startsWith('cast:fire')) && bar.find(g => g.key === k)).find(Boolean))
  let targets = $derived(group ? group.list.map(a => a.cmd.target).filter(Boolean) : [])
  const icon = c => c.type === 'attack' ? (c.ranged ? 'shot' : 'attack') : c.type === 'use_item' ? 'potion' : c.type === 'second_wind' ? 'heal'
    : c.type === 'cast' ? ({ fire_bolt: 'fire', burning_hands: 'fire', sacred_flame: 'radiant', guiding_bolt: 'radiant', magic_missile: 'magic', sleep: 'sleep', cure_wounds: 'heal', healing_word: 'heal', bless: 'radiant' }[c.spell] || 'magic')
    : c.type === 'action_surge' ? 'attack' : c.type === 'read_names' ? 'bell' : c.type === 'escape' ? 'disengage' : c.type

  function choose(g) {
    preview = []; pendingTarget = null
    if (!g.list[0].cmd.target) return send(g.list[0].cmd)
    selected = selected === g.key ? null : g.key
  }
  function tile(x, y) {
    if (busy || !board) return
    const unit = board.units.find(u => !u.out && u.pos[0] === x && u.pos[1] === y && targets.includes(u.id))
    if (unit) {
      const a = group.list.find(a => a.cmd.target === unit.id)
      if (!a) return
      const me = board.units.find(u => u.id === view.actor)
      let cells = []
      if (a.cmd.spell === 'burning_hands') cells = cone(board.rows, me.pos, unit.pos, 3)
      if (a.cmd.spell === 'sleep') cells = board.units.filter(u => u.side === 'foe' && !u.out && dist(u.pos, unit.pos) <= 1).map(u => u.pos)
      if (cells.length && pendingTarget !== unit.id) { preview = cells; pendingTarget = unit.id; return }
      return send(a.cmd)
    }
    const move = moves.find(m => m[0] === x && m[1] === y)
    if (move) send({ type: 'move', to: move })
  }
  let friendly = $derived(group?.key === 'cast:burning_hands' && board?.units.some(u => u.side === 'pc' && u.id !== view.actor && preview.some(c => c[0] === u.pos[0] && c[1] === u.pos[1])))

  async function send(cmd) {
    if (busy) return
    busy = true; error = ''; proposal = null; selected = null; preview = []; pendingTarget = null; story = []
    const rolling = cmd.type === 'roll' ? view.pending : null
    if (rolling) dice = { value: null, who: view.prompt }
    try {
      const r = await api(`games/${view.id}/command`, { seq: view.seq, command: cmd })
      await play(r.events, rolling)
      view = r.view; board = r.view.fight ? r.view.fight : null
    } catch (e) {
      error = e.message; dice = null
      await open(view.id)
    }
    busy = false
  }

  // ---- free text ----------------------------------------------------------
  let npc = $derived(view?.npcs.find(n => n.id === listener))
  async function say() {
    const text = words.trim()
    if (!text || busy || thinking) return
    const to = npc, game = view.id
    thinking = true; error = ''; proposal = null
    try {
      const r = await api(`games/${game}/say`, { text, npc: to?.id || null })
      if (view?.id !== game) return
      words = ''
      if (r.action) proposal = { ...r.action, seq: view.seq }
      else {
        const lines = [`${T.you_say}: ${text}`, `${r.speaker || T.gm}: ${r.reply}`]
        lines.forEach(tell); story = lines
      }
    } catch (e) { error = e.message }
    finally { thinking = false }
  }

  // ---- animations ----------------------------------------------------------
  const unit = id => board?.units.find(u => u.id === id)
  function add(list, item, ms) {
    item.key = ++key; fx[list].push(item)
    setTimeout(() => { fx[list] = fx[list].filter(i => i.key !== item.key) }, ms)
  }
  const float = (id, text, color) => unit(id) && add('floats', { at: [...unit(id).pos], text, color }, 1100)
  const tell = text => { if (!text) return; log.push(text); if (log.length > 120) log.shift() }
  const narr = ['clue_found', 'outcome', 'rumor_heard', 'night_started', 'night_event', 'encounter_started', 'encounter_ended', 'approach_offered', 'challenge_ended', 'level_up', 'rested', 'short_rest', 'alarm_raised', 'ending_reached', 'action_taken']

  async function play(events, rolling) {
    let spell = null
    for (const e of events) {
      const p = e.payload
      tell(e.text)
      if (e.text && narr.includes(e.type)) story.push(e.text)
      if (e.type === 'encounter_started') { board = e.board; banner = board.title; await wait(1100); banner = '' }
      else if (e.type === 'roll_resolved') {
        const ok = 'ok' in p ? p.ok : null
        if (rolling && p.request === rolling.id) {
          await wait(450); dice = { value: p.value, who: dice.who, ok, total: p.total }; await wait(1100); dice = null
          if (e.text) story.push(e.text)
        } else if (board) { float(p.actor, '🎲 ' + p.value, '#fff'); await wait(350) }
        else if (e.text) story.push(e.text)
      }
      else if (!board) continue
      else if (e.type === 'turn_advanced') { await wait(150) }
      else if (e.type === 'moved' && unit(p.actor)) { for (const sq of p.path) { unit(p.actor).pos = sq; await wait(150) } }
      else if (e.type === 'spell_cast') {
        spell = p.spell
        const a = unit(p.caster), b = unit(p.target), color = COLORS[p.spell]
        if (a) add('rings', { at: [...a.pos], color, scale: p.spell === 'toll' ? 14 : 1.6 }, 900)
        if (a && b && a !== b && !['cure_wounds', 'healing_word', 'burning_hands', 'sacred_flame', 'sleep'].includes(p.spell)) {
          const n = p.spell === 'magic_missile' ? 3 : 1
          for (let i = 0; i < n; i++) { add('shots', { from: [...a.pos], to: [...b.pos], color }, 420); await wait(130) }
        }
        if (b && ['sacred_flame', 'sleep'].includes(p.spell)) add('rings', { at: [...b.pos], color, scale: p.spell === 'sleep' ? 3 : 1.4 }, 900)
        await wait(380)
      }
      else if (e.type === 'area') { fx.areas = p.cells; await wait(550); fx.areas = [] }
      else if (e.type === 'damage') {
        const a = unit(p.source), b = unit(p.target)
        if (!b) continue
        const caster = ['brenna', 'tamsin', 'aldric', 'nyx'].includes(p.source) && spell
        if (a && a !== b && !caster) {
          if (dist(a.pos, b.pos) <= 1) { fx.lunge = { id: a.id, dx: (b.pos[0] - a.pos[0]) * 35, dy: (b.pos[1] - a.pos[1]) * 35 }; await wait(200) }
          else { add('shots', { kind: 'arrow', from: [...a.pos], to: [...b.pos] }, 420); await wait(380) }
        }
        if (p.amount) { fx.shake = b.id; float(b.id, '−' + p.amount, '#ff6b52') } else float(b.id, T.miss, '#cfc6b8')
        await wait(380); fx.lunge = null; fx.shake = null
      }
      else if (e.type === 'healed') { const b = unit(p.target); if (b) { add('rings', { at: [...b.pos], color: '#7ee08a' }, 900); float(b.id, '+' + p.amount, '#8ef09a'); if (b.health === 'down') b.health = 'bloodied' } await wait(450) }
      else if (e.type === 'condition_added') { const u = unit(p.target); if (u && e.text) { u.conditions.push(p.condition.name); float(u.id, e.text.split(' ').pop(), '#d7a0f0'); await wait(300) } }
      else if (e.type === 'foe_split') { board.units.push(e.unit); await wait(500) }
      else if (e.type === 'foe_left') { float(p.target, '💨', '#fff'); await wait(500); if (unit(p.target)) unit(p.target).out = true }
      else if (e.type === 'died') { const u = unit(p.actor); if (u) { u.health = 'down'; float(u.id, '✝', '#fff') } await wait(500) }
      else if (e.type === 'encounter_ended') { banner = e.text; await wait(1100); banner = ''; board = null }
      else if (e.type === 'level_up') { banner = e.text; await wait(1200); banner = '' }
      if (e.type === 'damage' || e.type === 'healed') {          // update the health ring
        const u = unit(p.target)
        if (u && u.side === 'pc') { const c = view.party.find(c => c.id === u.id); if (c) { c.cur = Math.max(0, Math.min(c.max, c.cur + (e.type === 'damage' ? -p.amount : p.amount))); u.health = c.cur <= 0 ? 'down' : c.cur === c.max ? 'full' : c.cur <= c.max / 2 ? 'bloodied' : 'hurt' } }
        else if (u && e.type === 'damage' && p.amount && u.health === 'full') u.health = 'hurt'
      }
    }
    dice = null
  }

  let visits = $derived(acts.filter(a => a.cmd.type === 'visit').map(a => a.cmd.place))
  let options = $derived(view?.phase !== 'fight' ? acts.filter(a => !['visit', 'roll'].includes(a.cmd.type)) : [])
  let mode = $derived(!view ? 'home' : view.phase === 'over' && !busy ? 'over' : board ? 'fight'
    : ['explore', 'night'].includes(view.phase) || !view.place ? 'map' : 'scene')
  let logEl = $state(null)
  $effect(() => { log.length; if (logEl) logEl.scrollTop = logEl.scrollHeight })
</script>

{#if !view}
  <main class="home">
    {#if me?.accounts && !me.user}
      <Login {me} {lang} failed={loginFailed} {setLang} submit={signIn} />
    {:else if meta}
      {#if me?.user}<div class="row"><small>{me.user}</small><button onclick={signOut}>{T.logout}</button></div>{/if}
      {#if joining}
        <h2>{T.join}</h2>
        <div class="heroes">
          {#each joining.party as h}
            <button class="hero {h.id}" disabled={!!h.player} onclick={() => sit(h.id)}><Icon name={h.id} size={44} /><span>{h.name}</span><small>{h.player || ''}</small></button>
          {/each}
        </div>
        {#if error}<p class="error">{error}</p>{/if}
      {/if}
      <img class="logo" src="/logo.svg" alt="Heronmoor">
      <h1>{meta.title}</h1>
      <p class="premise">{meta.premise}</p>
      <div class="langs">{#each ['it', 'en'] as l}<button class:on={lang === l} onclick={() => setLang(l)}>{l.toUpperCase()}</button>{/each}</div>
      {#if meta.latest}<button class="big" onclick={() => open(meta.latest)}>{T.resume}</button>{/if}
      <h2>{T.diff}</h2>
      <div class="row">{#each meta.difficulties as d}<button class:on={diff === d.id} onclick={() => diff = d.id}>{d.name}</button>{/each}</div>
      <h2>{T.who}</h2>
      <div class="row"><button class:on={control === 'all'} onclick={() => control = 'all'}>{T.all}</button><button class:on={control === 'one'} onclick={() => control = 'one'}>{T.one}</button>{#if me?.accounts}<button class:on={control === 'party'} onclick={() => control = 'party'}>{T.online}</button>{/if}</div>
      {#if control === 'party'}<small>{T.yours}</small>{/if}
      <div class="heroes">
        {#each meta.party as h}
          <button class="hero {h.id}" class:on={hero === h.id} onclick={() => hero = h.id}><Icon name={h.id} size={44} /><span>{build[h.id]?.name?.trim() || h.name}</span></button>
        {/each}
      </div>
      <small>{T.customise}</small>
      {#if sheetStats}
        <div class="builder">
          <label>{T.name}<input maxlength="20" placeholder={sheetStats.name} value={build[hero]?.name || ''} oninput={e => choice(hero, 'name', e.target.value)}></label>
          {#each meta.creation[hero] || [] as step (hero + step.id)}
            <fieldset>
              <legend>{step.name}</legend>
              {#each step.options as o (o.id)}
                <button class:on={picked(hero, step) === o.id} aria-pressed={picked(hero, step) === o.id} onclick={() => choice(hero, step.id, o.id)}><b>{o.name}</b><small>{o.desc}</small></button>
              {/each}
            </fieldset>
          {/each}
          <p class="stats">{T.hp} {sheetStats.hp} · {T.ac} {sheetStats.ac} · {T.melee} {sheetStats.dmg}{#if sheetStats.ranged} · {T.ranged} {sheetStats.ranged}{/if}</p>
        </div>
      {/if}
      {#if error}<p class="error">{error}</p>{/if}
      <button class="big primary" onclick={start}>{T.start}</button>
      <small>{T.icons}: game-icons.net (CC BY 3.0). {T.rules}: SRD 5.2.1 (CC BY 4.0). {T.software} AGPL-3.0{#if meta.source}, <a href={meta.source} target="_blank" rel="noreferrer">{T.source}</a>{/if}.</small>
    {/if}
  </main>
{:else}
  <div class="game">
    <header>
      <button onclick={home}>☰</button>
      <span>{T.act} {view.status.act} · {T.day} {view.status.day} · {view.status.actions} {view.status.actions === 1 ? T.act_one : T.act_left}</span>
      <span class="grow"></span>
      <span title={T.trust}>♥ {view.status.trust}</span>
      <span title="potion"><Icon name="potion" size={15} /> {view.status.potions}</span>
      <button class:on={fast} onclick={() => fast = !fast} aria-label={T.skip}>»</button>
      {#if view.table}<button onclick={() => sheet = !sheet} title={T.table}>👥 {Object.keys(view.table.seats).length}</button>{/if}
      <button onclick={() => sheet = !sheet}><Icon name="scroll" size={16} /></button>
    </header>

    <section class="party">
      {#each view.party as c (c.id)}
        <div class="pc {c.id}" class:actor={view.actor === c.id && mode === 'fight'} class:dead={c.dead}>
          <Icon name={c.id} size={22} />
          <div>
            <b>{c.name}</b>{#if view.table?.seats[c.id]} <small>{view.table.seats[c.id]}</small>{/if}
            <div class="hp"><i style="width:{100 * c.cur / Math.max(1, c.max)}%" class:low={c.cur <= c.max / 2}></i></div>
            <small>{c.cur}/{c.max}{#if c.slots} · {'●'.repeat(c.slots_left)}{'○'.repeat(Math.max(0, c.slots - c.slots_left))}{/if}</small>
            {#if c.conditions.length}<small class="cond">{c.conditions.join(', ')}</small>{/if}
          </div>
        </div>
      {/each}
    </section>

    <main class="stage">
      {#if mode === 'fight'}
        <Board {board} party={view.party} {fx} reach={moves} {targets} {preview} actor={view.actor} ontile={tile} />
      {:else if mode === 'map'}
        <Village places={view.places} open={visits} night={view.phase === 'night'} onvisit={id => send({ type: 'visit', place: id })} />
      {:else if mode === 'scene'}
        <div class="scene {view.place}">
          <div class="art"><Icon name={view.place} size={150} /></div>
          <h2>{view.places.find(p => p.id === view.place)?.name}</h2>
        </div>
      {:else}
        <div class="scene over"><div class="art"><Icon name="bell" size={120} /></div><h1>{view.ending.title}</h1><p>{view.ending.text}</p>
          <button class="big primary" onclick={home}>{T.new}</button></div>
      {/if}
      {#if banner}<div class="banner">{banner}</div>{/if}
      {#if dice}
        <div class="dice" class:spin={dice.value === null} class:ok={dice.ok === true} class:ko={dice.ok === false}>
          <div class="die"><Icon name="dice" size={150} />{#if dice.value !== null}<b>{dice.value}</b>{/if}</div>
          <p>{dice.who}</p>
          {#if dice.ok !== undefined && dice.ok !== null}<p class="verdict">{dice.ok ? T.ok : T.ko} ({dice.total})</p>{/if}
        </div>
      {/if}
    </main>

    <footer>
      {#if error}<p class="error">{error}</p>{/if}
      {#if story.length}<div class="story">{#each story as s}<p>{s}</p>{/each}</div>{/if}
      {#if !busy && view.phase !== 'over'}
        <p class="prompt">{view.prompt}{#if view.phase === 'fight' && board} <small>· {T.move} {board.move}</small>{/if}</p>
        {#if view.table?.waiting && view.table.me !== (view.actor || view.pending?.actor)}<p class="hint">{T.waiting} {view.table.waiting}…</p>{/if}
        {#if view.phase === 'roll' && acts.length}
          <button class="big primary roll" onclick={() => send(acts[0].cmd)}><Icon name="dice" size={26} /> {T.roll}{#if view.pending.mode} ({view.pending.mode > 0 ? '▲' : '▼'}){/if}</button>
        {:else if view.phase === 'fight'}
          {#if preview.length}<p class="hint">{T.confirm}{#if friendly} — {T.friends}{/if}</p>{/if}
          <div class="actions">
            {#each bar as g (g.key)}
              <button data-action={g.key} class:on={group?.key === g.key} class:end={g.key === 'end_turn'} onclick={() => choose(g)}><Icon name={icon(g.list[0].cmd)} size={22} /><span>{g.label}</span></button>
            {/each}
          </div>
        {:else}
          <div class="options">{#each options as a}<button onclick={() => send(a.cmd)}>{a.label}</button>{/each}</div>
        {/if}
        {#if proposal && proposal.seq === view.seq}
          <button class="primary" onclick={() => send(proposal.cmd)}>{T.doit}: {proposal.label}</button>
        {/if}
        {#if view.model}
          <form class="say" onsubmit={e => { e.preventDefault(); say() }}>
            {#if view.npcs.length}
              <select bind:value={listener} aria-label={T.to}>
                <option value="">{T.gm}</option>
                {#each view.npcs as n (n.id)}<option value={n.id}>{n.name} · {n.role}</option>{/each}
              </select>
            {/if}
            <input bind:value={words} maxlength="300" placeholder={thinking ? T.thinking : T.say} disabled={thinking} aria-label={T.say}>
            <button disabled={thinking || !words.trim()}>{T.send}</button>
          </form>
        {/if}
      {/if}
    </footer>

    <aside class:shown={sheet}>
      <button class="close" onclick={() => sheet = false}>×</button>
      {#if view.table}
        <h3>{T.table}</h3>
        <ul class="seats">
          {#each view.party as c (c.id)}
            <li><b>{c.name}</b> · {view.table.seats[c.id] || T.free}
              {#if view.table.seats[c.id] && (view.table.host || view.table.me === c.id)}
                <button onclick={() => release(c.id)}>{view.table.me === c.id ? T.leave_seat : T.release}</button>
              {/if}
            </li>
          {/each}
        </ul>
        {#if view.table.host}
          <button onclick={invite}>{T.invite}</button>
          {#if inviteLink}<p><small>{T.copy}</small></p><input class="invite" readonly value={inviteLink} onfocus={e => e.target.select()}>{/if}
        {/if}
      {/if}
      <h3>{T.clues}</h3>
      <ul>{#each view.clues as c}<li>{c}</li>{/each}</ul>
      <h3>{T.journal}</h3>
      <div class="log" bind:this={logEl}>{#each log as l}<p>{l}</p>{/each}</div>
    </aside>
  </div>
{/if}
