// Kør fra repoets rod efter ./ops/start.sh. Se docs/drift.md for den midlertidige installation af Playwright.
import { strict as assert } from 'node:assert'
import { mkdir, writeFile } from 'node:fs/promises'
import { chromium } from 'playwright-core'

const folder = 'app/static/design'
const origin = 'http://127.0.0.1:8200'
const browser = await chromium.launch({ channel: 'chrome' })
try {
  const page = await browser.newPage({ locale: 'da-DK', reducedMotion: 'reduce' })
  // Kun den lokale øvelse. Ingen adgangskoder, fælles kort eller eksterne billeder.
  await page.route('**/*', route => {
    const url = new URL(route.request().url())
    const local = /^\/(login$|Demo(\/|$)|static\/)/.test(url.pathname)
    const sample = /^\/C5(\/vis|\/godkend)?$/.test(url.pathname) && url.search === '?oevelse=1'
    return url.origin === origin && (local || sample) ? route.continue() : route.abort()
  })
  page.setDefaultTimeout(5000)
  async function click(action) {
    await clickVisible(page.locator('form[action="/Demo/' + action + '"] button'), action)
  }
  async function clickVisible(button, action) {
    // På en lille projektor skal hele knappen kunne ses uden at rulle.
    await page.setViewportSize({ width: 1280, height: 720 })
    const bottom = await button.evaluate(el => el.getBoundingClientRect().bottom + window.scrollY)
    assert.ok(bottom <= 720, 'Knappen til ' + action + ' er for langt nede')
    await button.click()
  }
  const images = new Map()
  async function capture(name) {
    await page.waitForLoadState('load')
    await page.locator('.demo-start, .handover, .demo-work').waitFor()
    console.log(name)
    assert.equal(await page.locator('.scene').count(), 1, name)
    assert.equal(await page.locator('input[type=password]:visible, .notice').count(), 0)
    for (const [view, width] of [['computer', 1366], ['mobil', 390]]) {
      await page.setViewportSize({ width, height: 840 })
      const height = await page.evaluate(() => document.documentElement.scrollHeight)
      await page.setViewportSize({ width, height })
      await page.evaluate(async () => {
        window.scrollTo(0, 0)
        await document.fonts.ready
        await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))
      })
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width, name)
      // Gem aldrig et billede med tomme rolleikoner eller en manglende illustration.
      const missing = await page.locator('.icon:visible, .scene:visible').evaluateAll(icons =>
        icons.filter(icon => !icon.getBBox().width || !icon.getBBox().height)
          .map(icon => icon.querySelector('use')?.getAttribute('href')))
      assert.deepEqual(missing, [], name + ' mangler ' + missing.join(', '))
      const image = await page.screenshot({ type: 'jpeg', quality: 87, animations: 'disabled' })
      images.set(name + '-' + view + '.jpg', image)
    }
  }

  await page.goto(origin + '/login')
  await capture('login')
  await page.locator('.c5-exercise').click()
  await page.locator('.demo-login button').click()
  for (const [role, first, second] of [
    ['indkoeb', 'forslag', 'C5'], ['modtagelse', 'levering', 'receive'],
    ['lager', 'placering', 'place'], ['salg', 'sell', 'dispatch'], ['oekonomi', 'betaling', 'pay'],
  ]) {
    await page.locator('body.role-' + role + ' .demo-work').waitFor()
    if (role === 'modtagelse') assert.match(await page.locator('.demo-work').innerText(), /C5-4711\/1/)
    await capture(role)
    if (role === 'salg') {
      assert.equal(await page.locator('[name=product_id]').inputValue(), 'V10001')
      await page.fill('[name=quantity]', '120')
    }
    await click(first)
    if (role === 'modtagelse') {
      await page.fill('[name=lot]', 'FISK-02')
      await page.fill('[name=expires_on]', '2026-12-31')
    }
    if (role === 'lager') {
      await page.fill('[name=location]', 'Køl A3')
      await page.selectOption('[name=status]', { label: 'Klar til salg' })
    }
    if (second === 'C5') {
      await clickVisible(page.locator('a[href="/C5?oevelse=1"]'), 'C5')
      await clickVisible(page.locator('form[action="/C5/vis?oevelse=1"] button[name=eksempel]'), 'prøvefil')
      await clickVisible(page.locator('form[action="/C5/godkend?oevelse=1"] button'), 'godkendelse')
    } else {
      await click(second)
    }
    await page.locator('.demo-done').waitFor()
    await capture(role + '-slut')
    if (role === 'oekonomi') break
    await click('videre')
    await page.locator('.demo-login').waitFor()
    if (role === 'indkoeb') await capture('login-slut')
    await page.locator('.demo-login button').click()
  }
  await mkdir(folder, { recursive: true })
  for (const [name, image] of images) await writeFile(folder + '/' + name, image)
  console.log(images.size + ' billeder af den lokale øvelse er gemt i ' + folder)
} finally {
  await browser.close()
}
