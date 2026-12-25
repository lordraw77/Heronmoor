<script>
  import icons from './icons.js'
  let { places, open, onvisit, night } = $props()
  const POS = { inn: [180, 215], pier: [120, 305], graveyard: [62, 75], mill: [62, 195], town_hall: [230, 138],
                chapel: [150, 105], maud_hut: [295, 300], rook_den: [305, 195], dam: [285, 62], old_harrow: [200, 385] }
  const short = n => n.replace('Locanda del ', '').replace('The ', '')
</script>

<svg class="village" class:night viewBox="0 0 360 440">
  <rect width="360" height="440" fill="#3a4a32" />
  <path d="M0 40Q60 20 100 45T200 30T360 20V0H0Z" fill="#2c3a28" />
  <path d="M0 330Q70 285 150 330T290 320Q340 325 360 300V440H0Z" fill="#1f4a5c" />
  <path class="wave" d="M20 370q14-10 28 0t28 0M250 395q14-10 28 0t28 0M90 420q14-10 28 0t28 0M300 350q14-10 28 0t28 0" stroke="#6fb3c4" stroke-width="3" fill="none" />
  <path d="M300 0Q296 50 270 90T250 200Q245 270 215 325" stroke="#1f4a5c" stroke-width="18" fill="none" stroke-linecap="round" />
  <path d="M252 68l64-14" stroke="#8b929a" stroke-width="12" stroke-linecap="round" />
  <path d="M62 75L150 105L180 215L62 195M180 215L120 305M180 215L230 138L285 62M180 215L305 195L295 300" stroke="#a8916a" stroke-width="7" stroke-dasharray="3 9" stroke-linecap="round" fill="none" opacity=".7" />
  {#each [[120,170],[145,245],[215,225],[210,190],[135,145],[100,130],[255,240],[30,135],[335,130],[195,70]] as [x, y]}
    <g transform="translate({x},{y})" opacity=".85"><rect x="-9" y="-5" width="18" height="13" fill="#8a7458" /><path d="M-12-5L0-15L12-5Z" fill="#6b3a2c" /><rect x="-2" y="1" width="5" height="7" fill="#e8b85a" class="window" /></g>
  {/each}
  {#each [[20,30],[40,120],[330,250],[340,80],[25,260],[115,45],[230,30],[60,290]] as [x, y]}
    <path d="M{x} {y - 16}l11 24h-22Z" fill="#24331f" />
  {/each}

  {#each Object.entries(POS) as [id, [x, y]] (id)}
    {@const p = places.find(q => q.id === id)}
    {@const can = open.includes(id)}
    {#if p}
      <g class="place" class:can class:seen={p.seen} transform="translate({x},{y})" role="button" tabindex={can ? 0 : -1}
         aria-label={p.name} data-place={id} onclick={() => can && onvisit(id)} onkeydown={e => e.key === 'Enter' && can && onvisit(id)}>
        <circle class="pin" r="24" />
        <svg x="-17" y="-17" width="34" height="34" viewBox="0 0 512 512">{@html icons[id]}</svg>
        {#if p.seen}<g transform="translate(18,-18)"><circle r="8" fill="#5b8c4a" /><path d="M-4 0l3 3l5-6" stroke="#fff" stroke-width="2" fill="none" /></g>{/if}
        <text y="38">{short(p.name)}</text>
      </g>
    {/if}
  {/each}
</svg>
