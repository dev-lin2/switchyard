import { defineConfig } from 'vitepress'

// Switchyard serves the built pages at /guide. The build fails on links to missing pages.
export default defineConfig({
  title: 'Switchyard guide',
  description: 'How to install, use and connect to Switchyard.',
  lang: 'en',
  base: '/guide/',
  ignoreDeadLinks: 'localhostLinks',
  srcExclude: ['superpowers/**', 'images/**'],
  head: [['link', { rel: 'icon', href: '/guide/logo.svg' }]],
  themeConfig: {
    logo: '/logo.svg',
    search: { provider: 'local' },
    outline: { label: 'On this page' },
    sidebar: [
      {
        text: 'Start',
        items: [
          { text: 'What Switchyard does', link: '/' },
          { text: 'Install on your computer', link: '/install/computer' },
          { text: 'Install on a server', link: '/install/server' },
        ],
      },
      {
        text: 'Use it',
        items: [
          { text: 'Chat', link: '/use/chat' },
          { text: 'Image to text', link: '/use/image-to-text' },
          { text: 'People and accounts', link: '/use/people' },
        ],
      },
      {
        text: 'Models',
        items: [
          { text: 'Add and choose models', link: '/models/add' },
          { text: 'Model settings', link: '/models/settings' },
        ],
      },
      {
        text: 'Connect apps',
        items: [
          { text: 'Create an API key', link: '/connect/api-key' },
          { text: 'Chatbox', link: '/connect/chatbox' },
          { text: 'Coding tools', link: '/connect/coding-tools' },
          { text: 'Your own code', link: '/connect/code' },
          { text: 'Image to text by API', link: '/connect/image-to-text' },
        ],
      },
      {
        text: 'Look after it',
        items: [
          { text: 'nginx and HTTPS', link: '/server/nginx' },
          { text: 'Back up, update, remove', link: '/server/maintain' },
          { text: 'Limits', link: '/server/limits' },
          { text: 'Fix problems', link: '/server/problems' },
        ],
      },
    ],
  },
})
