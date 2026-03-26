const DB_NAME = 'RAGEnterpriseDB'
const DB_VERSION = 1
const STORES = {
  chatMessages: 'chatMessages',
  documents: 'documents',
  settings: 'settings',
  apiCache: 'apiCache'
} as const

type StoreName = typeof STORES[keyof typeof STORES]

interface IndexedDBOptions {
  storeName: StoreName
  keyPath?: string
  indexes?: Array<{ name: string; keyPath: string; options?: IDBIndexParameters }>
}

class IndexedDBHelper {
  private db: IDBDatabase | null = null

  constructor() {
    this.initDB()
  }

  private initDB(): Promise<void> {
    return new Promise((resolve, reject) => {
      const request = indexedDB.open(DB_NAME, DB_VERSION)

      request.onerror = () => {
        console.error('IndexedDB 打开失败:', request.error)
        reject(request.error)
      }

      request.onsuccess = () => {
        this.db = request.result
        console.log('IndexedDB 打开成功')
        resolve()
      }

      request.onupgradeneeded = (event) => {
        const db = (event.target as IDBOpenDBRequest).result

        if (!db.objectStoreNames.contains(STORES.chatMessages)) {
          const chatStore = db.createObjectStore(STORES.chatMessages, { keyPath: 'id' })
          chatStore.createIndex('sessionId', 'sessionId', { unique: false })
          chatStore.createIndex('timestamp', 'timestamp', { unique: false })
        }

        if (!db.objectStoreNames.contains(STORES.documents)) {
          const docStore = db.createObjectStore(STORES.documents, { keyPath: 'id' })
          docStore.createIndex('name', 'name', { unique: false })
          docStore.createIndex('uploadTime', 'uploadTime', { unique: false })
        }

        if (!db.objectStoreNames.contains(STORES.settings)) {
          db.createObjectStore(STORES.settings, { keyPath: 'key' })
        }

        if (!db.objectStoreNames.contains(STORES.apiCache)) {
          const cacheStore = db.createObjectStore(STORES.apiCache, { keyPath: 'url' })
          cacheStore.createIndex('timestamp', 'timestamp', { unique: false })
        }
      }
    })
  }

  private async ensureDB(): Promise<IDBDatabase> {
    if (!this.db) {
      await this.initDB()
    }
    if (!this.db) {
      throw new Error('IndexedDB 未初始化')
    }
    return this.db
  }

  async add<T>(storeName: StoreName, data: T): Promise<void> {
    const db = await this.ensureDB()
    return new Promise((resolve, reject) => {
      const transaction = db.transaction([storeName], 'readwrite')
      const store = transaction.objectStore(storeName)
      const request = store.add(data)

      request.onsuccess = () => resolve()
      request.onerror = () => reject(request.error)
    })
  }

  async put<T>(storeName: StoreName, data: T): Promise<void> {
    const db = await this.ensureDB()
    return new Promise((resolve, reject) => {
      const transaction = db.transaction([storeName], 'readwrite')
      const store = transaction.objectStore(storeName)
      const request = store.put(data)

      request.onsuccess = () => resolve()
      request.onerror = () => reject(request.error)
    })
  }

  async get<T>(storeName: StoreName, key: IDBValidKey): Promise<T | undefined> {
    const db = await this.ensureDB()
    return new Promise((resolve, reject) => {
      const transaction = db.transaction([storeName], 'readonly')
      const store = transaction.objectStore(storeName)
      const request = store.get(key)

      request.onsuccess = () => resolve(request.result as T | undefined)
      request.onerror = () => reject(request.error)
    })
  }

  async getAll<T>(storeName: StoreName): Promise<T[]> {
    const db = await this.ensureDB()
    return new Promise((resolve, reject) => {
      const transaction = db.transaction([storeName], 'readonly')
      const store = transaction.objectStore(storeName)
      const request = store.getAll()

      request.onsuccess = () => resolve(request.result as T[])
      request.onerror = () => reject(request.error)
    })
  }

  async getByIndex<T>(storeName: StoreName, indexName: string, key: IDBValidKey): Promise<T[]> {
    const db = await this.ensureDB()
    return new Promise((resolve, reject) => {
      const transaction = db.transaction([storeName], 'readonly')
      const store = transaction.objectStore(storeName)
      const index = store.index(indexName)
      const request = index.getAll(key)

      request.onsuccess = () => resolve(request.result as T[])
      request.onerror = () => reject(request.error)
    })
  }

  async delete(storeName: StoreName, key: IDBValidKey): Promise<void> {
    const db = await this.ensureDB()
    return new Promise((resolve, reject) => {
      const transaction = db.transaction([storeName], 'readwrite')
      const store = transaction.objectStore(storeName)
      const request = store.delete(key)

      request.onsuccess = () => resolve()
      request.onerror = () => reject(request.error)
    })
  }

  async clear(storeName: StoreName): Promise<void> {
    const db = await this.ensureDB()
    return new Promise((resolve, reject) => {
      const transaction = db.transaction([storeName], 'readwrite')
      const store = transaction.objectStore(storeName)
      const request = store.clear()

      request.onsuccess = () => resolve()
      request.onerror = () => reject(request.error)
    })
  }

  async count(storeName: StoreName): Promise<number> {
    const db = await this.ensureDB()
    return new Promise((resolve, reject) => {
      const transaction = db.transaction([storeName], 'readonly')
      const store = transaction.objectStore(storeName)
      const request = store.count()

      request.onsuccess = () => resolve(request.result)
      request.onerror = () => reject(request.error)
    })
  }

  async cacheApiResponse(url: string, data: any, ttl = 3600000): Promise<void> {
    const cacheData = {
      url,
      data,
      timestamp: Date.now(),
      ttl
    }
    await this.put(STORES.apiCache, cacheData)
  }

  async getCachedApiResponse(url: string): Promise<any | null> {
    const cached = await this.get<{ url: string; data: any; timestamp: number; ttl: number }>(STORES.apiCache, url)
    if (!cached) return null
    
    if (Date.now() - cached.timestamp > cached.ttl) {
      await this.delete(STORES.apiCache, url)
      return null
    }
    
    return cached.data
  }

  async saveChatMessage(message: any): Promise<void> {
    await this.add(STORES.chatMessages, {
      ...message,
      id: message.id || crypto.randomUUID(),
      timestamp: message.timestamp || Date.now()
    })
  }

  async getChatMessages(sessionId: string): Promise<any[]> {
    return await this.getByIndex(STORES.chatMessages, 'sessionId', sessionId)
  }
}

export const indexedDBHelper = new IndexedDBHelper()
export { STORES }
export type { StoreName }
