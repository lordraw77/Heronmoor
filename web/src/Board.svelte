<script>
  import icons from './icons.js'
  let { board, party, fx, reach, targets, preview, actor, ontile } = $props()
  const S = 100
  const THEMES = {
    wood: { a: '#5a4330', b: '#523d2c', wall: '#2a1f17', edge: '#7a5c3f', props: ['table', 'barrel'] },
    pier: { a: '#6a5238', b: '#604a33', wall: '#2a2018', edge: '#8a6c48', props: ['barrel', 'crate'] },
    grass: { a: '#3c4a30', b: '#37442c', wall: '#1d2618', edge: '#55663f', props: ['tombstone', 'tree'] },
    mill: { a: '#574a36', b: '#4f4331', wall: '#261f16', edge: '#776446', props: ['crate', 'barrel'] },
    hall: { a: '#4a4550', b: '#433f49', wall: '#211e26', edge: '#6b6473', props: ['shelf', 'table'] },
    square: { a: '#55504a', b: '#4d4843', wall: '#262320', edge: '#77706a', props: ['cart', 'barrel'] },
    stone: { a: '#474a50', b: '#404349', wall: '#1f2125', edge: '#686c74', props: ['candle', 'block'] },
    mud: { a: '#4a3f2c', b: '#443a28', wall: '#221c12', edge: '#66573c', props: ['log', 'barrel'] },
    cave: { a: '#403a35', b: '#39342f', wall: '#161310', edge: '#59514a', props: ['rock', 'pile'] },
    dam: { a: '#4d5258', b: '#464a50', wall: '#1e2226', edge: '#6e757d', props: ['block', 'pile'] },
    deep: { a: '#23424a', b: '#1f3b43', wall: '#0c1d22', edge: '#356069', props: ['pile', 'block'] },
  }
  let th = $derived(THEMES[board.theme] || THEMES.stone)
  let W = $derived(board.rows[0].length), H = $derived(board.rows.length)
  const hash = (x, y) => Math.abs((x * 73856093) ^ (y * 19349663)) % 97
  let cells = $derived(board.rows.flatMap((r, y) => [...r].map((ch, x) => ({ x, y, ch, h: hash(x, y) }))))
  const has = (list, x, y) => list.some(c => c[0] === x && c[1] === y)
  const COLORS = { brenna: '#c0563b', tamsin: '#5b8c4a', aldric: '#d0a63c', nyx: '#5570c4' }
  const HEALTH = { full: 1, hurt: .66, bloodied: .33, down: 0 }
  const HCOL = { full: '#7ec26a', hurt: '#d9c25b', bloodied: '#e0654d', down: '#666' }
  // numbers only for the party: the server never sends enemy hit points
  const hp = u => u.side === 'pc' && party.find(c => c.id === u.id)
  const fill = (u, c) => c ? Math.max(0, Math.min(1, c.cur / Math.max(1, c.max))) : HEALTH[u.health]
  const at = id => board.units.find(u => u.id === id)
</script>

<svg class="board" viewBox="0 0 {W * S} {H * S}" role="application" aria-label={board.title}>
  {#each cells as c (c.x + ',' + c.y)}
    <g transform="translate({c.x * S},{c.y * S})">
      <rect width={S} height={S} fill={(c.x + c.y) % 2 ? th.a : th.b} />
      {#if c.ch === '#'}
        <rect width={S} height={S} fill={th.wall} />
        <path d="M0 50H100M50 0V50M22 50V100M76 50V100" stroke={th.edge} stroke-width="3" opacity=".35" fill="none" />
      {:else if c.ch === '~'}
        <rect width={S} height={S} fill="#1f4a5c" />
        <path class="wave" style="animation-delay:-{c.h % 30 / 10}s" d="M8 35q12-10 24 0t24 0M40 70q12-10 24 0t24 0" stroke="#6fb3c4" stroke-width="4" fill="none" />
      {:else if c.ch === ','}
        <circle cx={20 + c.h % 40} cy={30 + c.h % 30} r="9" fill={th.wall} opacity=".55" />
        <circle cx={60 + c.h % 25} cy={70 - c.h % 20} r="13" fill={th.wall} opacity=".45" />
      {:else if c.h % 4 === 0}
        <path d="M{c.h % 50 + 10} {c.h % 60 + 20}l22 6" stroke={th.edge} stroke-width="3" opacity=".4" />
      {/if}
      {#if c.ch === 'o'}
        <ellipse cx="50" cy="82" rx="36" ry="10" fill="#000" opacity=".35" />
        <svg x="10" y="6" width="80" height="80" viewBox="0 0 512 512" style="color:{th.edge};filter:brightness(1.5)">{@html icons[th.props[c.h % 2]]}</svg>
      {/if}
    </g>
  {/each}

  {#each reach as [x, y] (x + ',' + y)}
    <rect class="reach" x={x * S + 6} y={y * S + 6} width="88" height="88" rx="18" />
  {/each}
  {#each preview as [x, y] ('p' + x + ',' + y)}
    <rect class="area" x={x * S} y={y * S} width={S} height={S} />
  {/each}

  {#each [...board.units].sort((a, b) => (a.health !== 'down') - (b.health !== 'down')) as u (u.id)}
    {#if !u.out && u.pos}
      {@const c = hp(u)}
      <g class="token" class:down={u.health === 'down'} class:actor={u.id === actor}
         style="transform:translate({u.pos[0] * S}px,{u.pos[1] * S}px)">
        <g class="body" class:shake={fx.shake === u.id} class:lunge={fx.lunge?.id === u.id}
           style="--dx:{fx.lunge?.dx || 0}px;--dy:{fx.lunge?.dy || 0}px">
          <ellipse cx="50" cy="86" rx="34" ry="9" fill="#000" opacity=".4" />
          <circle cx="50" cy="48" r="44" fill={u.side === 'pc' ? COLORS[u.kind] : '#4a1f22'} stroke="#0d0b0a" stroke-width="4" />
          <svg x="18" y="16" width="64" height="64" viewBox="0 0 512 512" style="color:#f7ecd8">{@html icons[u.kind]}</svg>
          {#if u.side === 'foe' && u.id.match(/_(\d+)$/)}
            <g><circle cx="84" cy="14" r="15" fill="#120e0c" /><text x="84" y="21" class="num">{u.id.split('_').pop()}</text></g>
          {/if}
          <g class="life">
            <rect x="6" y="76" width="88" height="22" rx="6" fill="#120e0c" stroke="#000" stroke-width="2" />
            <rect x="9" y="79" width={82 * fill(u, c)} height="16" rx="4" fill={HCOL[u.health]} />
            {#if c}<text x="50" y="93" class="hpnum">{c.cur}/{c.max}</text>{/if}
          </g>
          {#each u.conditions.slice(0, 3) as cond, i}
            <g><circle cx={14 + i * 22} cy="12" r="10" fill="#b36bd4" stroke="#000" /><text x={14 + i * 22} y="17" class="cond">{cond[0].toUpperCase()}</text><title>{cond}</title></g>
          {/each}
        </g>
      </g>
    {/if}
  {/each}

  {#each cells as c ('h' + c.x + ',' + c.y)}
    <rect class="hit" x={c.x * S} y={c.y * S} width={S} height={S} data-x={c.x} data-y={c.y}
          role="button" tabindex="-1" aria-label="{c.x},{c.y}" onclick={() => ontile(c.x, c.y)} onkeydown={() => {}} />
  {/each}

  {#each targets as id (id)}
    {#if at(id)}<circle class="target" cx={at(id).pos[0] * S + 50} cy={at(id).pos[1] * S + 48} r="50" />{/if}
  {/each}

  {#each fx.areas as [x, y] ('a' + x + ',' + y)}
    <rect class="burst" x={x * S} y={y * S} width={S} height={S} />
  {/each}
  {#each fx.shots as s (s.key)}
    <g class="shot" style="--x0:{s.from[0] * S + 50}px;--y0:{s.from[1] * S + 48}px;--x1:{s.to[0] * S + 50}px;--y1:{s.to[1] * S + 48}px;--a:{Math.atan2(s.to[1] - s.from[1], s.to[0] - s.from[0])}rad">
      {#if s.kind === 'arrow'}<path d="M-40 0H28M28 0l-18-10M28 0l-18 10" stroke="#f1e2c0" stroke-width="7" fill="none" />
      {:else}<circle r="26" fill={s.color} opacity=".35" /><circle r="13" fill={s.color} /><path d="M-70 0H-16" stroke={s.color} stroke-width="9" opacity=".6" />{/if}
    </g>
  {/each}
  {#each fx.rings as r (r.key)}
    <circle class="ring" cx={r.at[0] * S + 50} cy={r.at[1] * S + 48} r="40" stroke={r.color} style="--to:{r.scale || 2}" />
  {/each}
  {#each fx.floats as f (f.key)}
    <text class="float" x={f.at[0] * S + 50} y={f.at[1] * S + 30} fill={f.color}>{f.text}</text>
  {/each}
</svg>
