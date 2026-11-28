/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** 后端 API 前缀，默认走 Vite 代理的 /api */
  readonly VITE_API_BASE: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
