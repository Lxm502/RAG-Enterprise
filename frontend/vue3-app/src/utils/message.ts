import { ElMessage, type MessageParams } from 'element-plus'
import { useI18n } from 'vue-i18n'

export const useMessage = () => {
  const { t } = useI18n()

  const show = (options: string | MessageParams) => {
    return ElMessage(options)
  }

  const success = (message?: string) => {
    return ElMessage.success(message || t('common.success'))
  }

  const warning = (message: string) => {
    return ElMessage.warning(message)
  }

  const error = (message: string) => {
    return ElMessage.error(message)
  }

  const info = (message: string) => {
    return ElMessage.info(message)
  }

  return {
    show,
    success,
    warning,
    error,
    info,
  }
}
