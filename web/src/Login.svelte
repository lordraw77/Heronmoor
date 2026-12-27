<script>
  let { me, lang, failed, setLang, submit } = $props()
  const TXT = {
    it: { signin: 'Accedi', signup: 'Crea un account', name: 'Nome', password: 'Password', code: 'Codice di invito',
          sso: 'Accedi con il provider aziendale', failed: 'Accesso con il provider non riuscito.' },
    en: { signin: 'Sign in', signup: 'Create an account', name: 'Name', password: 'Password', code: 'Invite code',
          sso: 'Sign in with single sign-on', failed: 'Single sign-on failed.' },
  }
  let T = $derived(TXT[lang])
  let registering = $state(false), name = $state(''), password = $state(''), code = $state(''), error = $state('')

  async function send(e) {
    e.preventDefault()
    error = ''
    try { await submit(registering ? 'register' : 'login', { name, password, code }) }
    catch (x) { error = x.message }
  }
</script>

<img class="logo" src="/logo.svg" alt="Heronmoor">
<div class="langs">{#each ['it', 'en'] as l}<button class:on={lang === l} onclick={() => setLang(l)}>{l.toUpperCase()}</button>{/each}</div>
<div class="row">
  <button class:on={!registering} onclick={() => { registering = false; error = '' }}>{T.signin}</button>
  <button class:on={registering} onclick={() => { registering = true; error = '' }}>{T.signup}</button>
</div>
<form class="builder" onsubmit={send}>
  <label>{T.name}<input bind:value={name} autocomplete="username" maxlength="30" required></label>
  <label>{T.password}<input type="password" bind:value={password} autocomplete={registering ? 'new-password' : 'current-password'} maxlength="200" required></label>
  {#if registering && me.code_required}<label>{T.code}<input type="password" bind:value={code} autocomplete="off" required></label>{/if}
  <button class="big primary">{registering ? T.signup : T.signin}</button>
</form>
{#if error}<p class="error">{error}</p>{:else if failed}<p class="error">{T.failed}</p>{/if}
{#if me.oidc}<a href="/api/auth/oidc/login">{T.sso}</a>{/if}
