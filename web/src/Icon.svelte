<script>
  import icons from './icons.js'
  let { name, size = 20 } = $props()
</script>
<svg viewBox="0 0 512 512" width={size} height={size} aria-hidden="true">{@html icons[name] || icons.dice}</svg>
