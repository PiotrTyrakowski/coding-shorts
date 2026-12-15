const { chromium } = require('playwright-core')
const assert = require('node:assert/strict')
const input = require('node:readline').createInterface({ input: process.stdin })
const lines = input[Symbol.asyncIterator]()

async function publish(agent) {
  console.log(agent)
  assert.equal((await lines.next()).value, 'updated')
}

async function check() {
  const [url, invite] = JSON.parse((await lines.next()).value)
  const browser = await chromium.launch({channel: 'chrome'})
  try {
    const page = await browser.newPage({viewport: {width: 390, height: 844}, isMobile: true, hasTouch: true})
    page.setDefaultTimeout(9000)
    const project = name => page.waitForFunction(value => document.querySelector('header strong').textContent === value, name)
    const item = name => page.getByRole('button', {name, exact: true})
    await page.goto(url + '#pair=' + invite)
    await page.getByText('Phone paired').waitFor()
    await project('claude & App')
    await publish('codex')
    await project('codex & App')
    console.log('PASS new project appeared without tapping or reloading')
    await item('Reply to Codex').tap()
    const field = page.getByRole('textbox')
    await field.fill('Keep this draft')
    await publish('claude')
    await page.waitForTimeout(5400)
    assert.equal(await field.inputValue(), 'Keep this draft')
    await item('Close reply').tap()
    await page.getByText(/Finish your reply/).waitFor()
    page.once('dialog', dialog => dialog.dismiss())
    await item('Refresh feed').tap()
    await item('Reply to Codex').tap()
    assert.equal(await field.inputValue(), 'Keep this draft')
    await field.fill('')
    await item('Close reply').tap()
    await project('claude & App')
    console.log('PASS a draft blocked refresh until cleared')
    await publish('codex')
    await item('Refresh feed').tap()
    await project('codex & App')
    await page.waitForFunction(() => document.querySelector('video').currentTime > .1)
    for (let i = 0; i < 10; i++) {
      await page.locator('section').nth((i + 1) % 2).evaluate(node => node.scrollIntoView({behavior: 'instant'}))
      await page.waitForTimeout(70)
    }
    await page.waitForFunction(() => {
      const [a, b] = document.querySelectorAll('video')
      return a.currentTime > .3 && !a.paused && b.paused
    })
    await item('Reply to Codex').tap()
    await page.waitForFunction(() => [...document.querySelectorAll('video')].every(video => video.paused))
    console.log('PASS manual refresh, fast swipes and pause during replies')
  } finally {
    await browser.close()
  }
}

check().catch(error => { console.error(error.message); process.exitCode = 1 }).finally(() => input.close())
