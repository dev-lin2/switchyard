import '@fontsource-variable/archivo/wdth.css'
import { onContentUpdated } from 'vitepress'
import DefaultTheme from 'vitepress/theme-without-fonts'
import { h } from 'vue'
import './style.css'

const EXAMPLE = 'http://localhost:8000'

/** On pages with the class `uses-address`, examples show the address this guide was opened at, ready to copy. */
function showRealAddress() {
  const page = document.querySelector('.uses-address .vp-doc')
  if (!page) return
  const walker = document.createTreeWalker(page, NodeFilter.SHOW_TEXT)
  while (walker.nextNode()) {
    const text = walker.currentNode as Text
    if (text.data.includes(EXAMPLE)) text.data = text.data.replaceAll(EXAMPLE, location.origin)
  }
}

// VitePress's own menu would look for these pages inside the guide.
const appLinks = () => h('div', { class: 'app-links' }, [
  h('a', { href: '/docs', target: '_blank' }, 'API reference'),
  h('a', { href: '/', target: '_self' }, 'Open Switchyard'),
])

export default {
  extends: DefaultTheme,
  Layout: () => h(DefaultTheme.Layout, null, { 'nav-bar-content-after': appLinks, 'nav-screen-content-after': appLinks }),
  setup: () => onContentUpdated(showRealAddress),
}
