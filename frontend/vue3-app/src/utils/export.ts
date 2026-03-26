import * as XLSX from 'xlsx'
import html2canvas from 'html2canvas'
import jsPDF from 'jspdf'
import { ElMessage } from 'element-plus'

export type ExportType = 'excel' | 'pdf'

export interface ExportProgress {
  type: ExportType
  status: 'idle' | 'exporting' | 'completed' | 'error'
  progress: number
  message: string
}

export interface ChatMessageExport {
  role: string
  content: string
  timestamp?: string
}

export interface DocumentExport {
  id: string
  filename: string
  file_size: number
  chunk_count: number
  created_at: string
}

export interface AnalyticsExport {
  statistics: {
    total_count: number
    average_response_time_ms: number
    error_count: number
    error_rate: number
  }
  document_statistics: {
    total_documents: number
    documents_by_type?: Record<string, number>
  }
  query_trend: {
    data: Array<{ date: string; count: number }>
  }
  popular_keywords: {
    keywords: Array<{ word: string; count: number }>
  }
}

export class ExportService {
  static updateProgress: (progress: ExportProgress) => void = () => {}

  static setProgressHandler(handler: (progress: ExportProgress) => void) {
    this.updateProgress = handler
  }

  static async exportChatToExcel(messages: ChatMessageExport[], filename: string = '对话记录') {
    this.updateProgress({
      type: 'excel',
      status: 'exporting',
      progress: 0,
      message: '正在准备数据...'
    })

    try {
      const data = messages.map((msg, index) => ({
        '序号': index + 1,
        '角色': msg.role === 'user' ? '用户' : '助手',
        '内容': msg.content,
        '时间': msg.timestamp || ''
      }))

      this.updateProgress({
        type: 'excel',
        status: 'exporting',
        progress: 50,
        message: '正在生成Excel文件...'
      })

      const ws = XLSX.utils.json_to_sheet(data)
      const wb = XLSX.utils.book_new()
      XLSX.utils.book_append_sheet(wb, ws, '对话记录')

      ws['!cols'] = [
        { wch: 8 },
        { wch: 10 },
        { wch: 80 },
        { wch: 20 }
      ]

      this.updateProgress({
        type: 'excel',
        status: 'exporting',
        progress: 90,
        message: '正在下载文件...'
      })

      XLSX.writeFile(wb, `${filename}.xlsx`)

      this.updateProgress({
        type: 'excel',
        status: 'completed',
        progress: 100,
        message: '导出成功！'
      })

      ElMessage.success('Excel导出成功')
    } catch (error) {
      this.updateProgress({
        type: 'excel',
        status: 'error',
        progress: 0,
        message: '导出失败'
      })
      ElMessage.error('Excel导出失败')
      console.error(error)
    }
  }

  static async exportChatToPDF(messages: ChatMessageExport[], filename: string = '对话记录') {
    this.updateProgress({
      type: 'pdf',
      status: 'exporting',
      progress: 0,
      message: '正在准备数据...'
    })

    try {
      const pdf = new jsPDF('p', 'mm', 'a4')
      const pageWidth = 210
      const pageHeight = 297
      const margin = 20
      const contentWidth = pageWidth - 2 * margin
      let yPosition = margin

      pdf.setFontSize(18)
      pdf.text(filename, margin, yPosition)
      yPosition += 15

      pdf.setFontSize(10)
      pdf.text(`导出时间: ${new Date().toLocaleString('zh-CN')}`, margin, yPosition)
      yPosition += 15

      this.updateProgress({
        type: 'pdf',
        status: 'exporting',
        progress: 20,
        message: '正在生成PDF...'
      })

      for (let i = 0; i < messages.length; i++) {
        const msg = messages[i]
        
        if (yPosition > pageHeight - margin) {
          pdf.addPage()
          yPosition = margin
        }

        pdf.setFontSize(12)
        pdf.setFont('helvetica', 'bold')
        const roleText = msg.role === 'user' ? '用户' : '助手'
        pdf.text(roleText, margin, yPosition)
        yPosition += 7

        pdf.setFontSize(10)
        pdf.setFont('helvetica', 'normal')
        
        const contentLines = pdf.splitTextToSize(msg.content, contentWidth)
        for (const line of contentLines) {
          if (yPosition > pageHeight - margin) {
            pdf.addPage()
            yPosition = margin
          }
          pdf.text(line, margin, yPosition)
          yPosition += 5
        }
        
        yPosition += 8

        this.updateProgress({
          type: 'pdf',
          status: 'exporting',
          progress: 20 + Math.floor(((i + 1) / messages.length) * 70),
          message: '正在生成PDF...'
        })
      }

      this.updateProgress({
        type: 'pdf',
        status: 'exporting',
        progress: 95,
        message: '正在下载文件...'
      })

      pdf.save(`${filename}.pdf`)

      this.updateProgress({
        type: 'pdf',
        status: 'completed',
        progress: 100,
        message: '导出成功！'
      })

      ElMessage.success('PDF导出成功')
    } catch (error) {
      this.updateProgress({
        type: 'pdf',
        status: 'error',
        progress: 0,
        message: '导出失败'
      })
      ElMessage.error('PDF导出失败')
      console.error(error)
    }
  }

  static async exportDocumentsToExcel(documents: DocumentExport[], filename: string = '文档列表') {
    this.updateProgress({
      type: 'excel',
      status: 'exporting',
      progress: 0,
      message: '正在准备数据...'
    })

    try {
      const data = documents.map((doc, index) => ({
        '序号': index + 1,
        '文件名': doc.filename,
        '文件大小': this.formatFileSize(doc.file_size),
        '分块数量': doc.chunk_count,
        '上传时间': this.formatDate(doc.created_at)
      }))

      this.updateProgress({
        type: 'excel',
        status: 'exporting',
        progress: 50,
        message: '正在生成Excel文件...'
      })

      const ws = XLSX.utils.json_to_sheet(data)
      const wb = XLSX.utils.book_new()
      XLSX.utils.book_append_sheet(wb, ws, '文档列表')

      ws['!cols'] = [
        { wch: 8 },
        { wch: 40 },
        { wch: 15 },
        { wch: 12 },
        { wch: 20 }
      ]

      this.updateProgress({
        type: 'excel',
        status: 'exporting',
        progress: 90,
        message: '正在下载文件...'
      })

      XLSX.writeFile(wb, `${filename}.xlsx`)

      this.updateProgress({
        type: 'excel',
        status: 'completed',
        progress: 100,
        message: '导出成功！'
      })

      ElMessage.success('Excel导出成功')
    } catch (error) {
      this.updateProgress({
        type: 'excel',
        status: 'error',
        progress: 0,
        message: '导出失败'
      })
      ElMessage.error('Excel导出失败')
      console.error(error)
    }
  }

  static async exportAnalyticsToExcel(data: AnalyticsExport, filename: string = '数据分析报告') {
    this.updateProgress({
      type: 'excel',
      status: 'exporting',
      progress: 0,
      message: '正在准备数据...'
    })

    try {
      const wb = XLSX.utils.book_new()

      const statsSheet = XLSX.utils.json_to_sheet([
        { 指标: '总查询次数', 值: data.statistics.total_count },
        { 指标: '平均响应时间(ms)', 值: data.statistics.average_response_time_ms },
        { 指标: '错误次数', 值: data.statistics.error_count },
        { 指标: '错误率(%)', 值: data.statistics.error_rate },
        { 指标: '文档总数', 值: data.document_statistics.total_documents }
      ])
      XLSX.utils.book_append_sheet(wb, statsSheet, '统计概览')

      this.updateProgress({
        type: 'excel',
        status: 'exporting',
        progress: 30,
        message: '正在生成查询趋势表...'
      })

      const trendSheet = XLSX.utils.json_to_sheet(data.query_trend.data)
      XLSX.utils.book_append_sheet(wb, trendSheet, '查询趋势')

      this.updateProgress({
        type: 'excel',
        status: 'exporting',
        progress: 60,
        message: '正在生成热门关键词表...'
      })

      const keywordsSheet = XLSX.utils.json_to_sheet(data.popular_keywords.keywords)
      XLSX.utils.book_append_sheet(wb, keywordsSheet, '热门关键词')

      this.updateProgress({
        type: 'excel',
        status: 'exporting',
        progress: 90,
        message: '正在下载文件...'
      })

      XLSX.writeFile(wb, `${filename}.xlsx`)

      this.updateProgress({
        type: 'excel',
        status: 'completed',
        progress: 100,
        message: '导出成功！'
      })

      ElMessage.success('Excel导出成功')
    } catch (error) {
      this.updateProgress({
        type: 'excel',
        status: 'error',
        progress: 0,
        message: '导出失败'
      })
      ElMessage.error('Excel导出失败')
      console.error(error)
    }
  }

  static async exportElementToPDF(element: HTMLElement, filename: string = '导出') {
    this.updateProgress({
      type: 'pdf',
      status: 'exporting',
      progress: 0,
      message: '正在捕获页面...'
    })

    try {
      const canvas = await html2canvas(element, {
        scale: 2,
        useCORS: true,
        backgroundColor: '#ffffff'
      })

      this.updateProgress({
        type: 'pdf',
        status: 'exporting',
        progress: 50,
        message: '正在生成PDF...'
      })

      const imgWidth = 210
      const pageHeight = 297
      const imgHeight = (canvas.height * imgWidth) / canvas.width
      let heightLeft = imgHeight
      let position = 0

      const pdf = new jsPDF('p', 'mm', 'a4')

      if (imgHeight < pageHeight) {
        pdf.addImage(canvas.toDataURL('image/png'), 'PNG', 0, 0, imgWidth, imgHeight)
      } else {
        while (heightLeft >= 0) {
          pdf.addImage(canvas.toDataURL('image/png'), 'PNG', 0, position, imgWidth, imgHeight)
          heightLeft -= pageHeight
          position -= pageHeight
          if (heightLeft >= 0) {
            pdf.addPage()
          }
        }
      }

      this.updateProgress({
        type: 'pdf',
        status: 'exporting',
        progress: 90,
        message: '正在下载文件...'
      })

      pdf.save(`${filename}.pdf`)

      this.updateProgress({
        type: 'pdf',
        status: 'completed',
        progress: 100,
        message: '导出成功！'
      })

      ElMessage.success('PDF导出成功')
    } catch (error) {
      this.updateProgress({
        type: 'pdf',
        status: 'error',
        progress: 0,
        message: '导出失败'
      })
      ElMessage.error('PDF导出失败')
      console.error(error)
    }
  }

  private static formatFileSize(bytes: number): string {
    if (bytes === 0) return '0 B'
    const k = 1024
    const sizes = ['B', 'KB', 'MB', 'GB']
    const i = Math.floor(Math.log(bytes) / Math.log(k))
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i]
  }

  private static formatDate(dateStr: string): string {
    const date = new Date(dateStr)
    return date.toLocaleDateString('zh-CN', {
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit'
    })
  }
}
