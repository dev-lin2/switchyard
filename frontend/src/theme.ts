import { ref } from 'vue'

export type Theme = 'system' | 'light' | 'dark'
export const themes: { id: Theme; label: string }[] = [
  { id: 'system', label: 'Match this device' }, { id: 'light', label: 'Light' }, { id: 'dark', label: 'Dark' },
]
// index.html applies the saved theme before the page is drawn, so it never flashes.
export const theme = ref<Theme>((document.documentElement.dataset.theme as Theme) || 'system')

export function setTheme(value: Theme) {
  theme.value = value
  if (value === 'system') delete document.documentElement.dataset.theme
  else document.documentElement.dataset.theme = value
  try { localStorage.setItem('theme', value) } catch { /* Private windows may refuse. The choice then lasts until reload. */ }
}
