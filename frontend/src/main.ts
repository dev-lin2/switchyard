import { createApp } from 'vue'
import App from './App.vue'
import { router } from './router'
import '@fontsource-variable/archivo/wdth.css'
import './style.css'

createApp(App).use(router).mount('#app')
