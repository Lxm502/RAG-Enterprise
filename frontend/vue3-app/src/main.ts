import { createApp } from 'vue'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import zhCn from 'element-plus/es/locale/lang/zh-cn'
import en from 'element-plus/es/locale/lang/en'
import * as ElementPlusIconsVue from '@element-plus/icons-vue'
import App from './App.vue'
import router from './router'
import { i18n } from './locales'
import './styles/main.scss'
import { registerSW } from './utils/pwa'
import { initNetworkListener } from './utils/network'

const app = createApp(App)
const pinia = createPinia()

for (const [key, component] of Object.entries(ElementPlusIconsVue)) {
  app.component(key, component)
}

const getElementPlusLocale = () => {
  const locale = localStorage.getItem('locale') || 'zh-CN'
  return locale === 'zh-CN' ? zhCn : en
}

app.use(pinia)
app.use(router)
app.use(ElementPlus, {
  locale: getElementPlusLocale(),
})
app.use(i18n)

app.mount('#app')

registerSW()
initNetworkListener(router)

