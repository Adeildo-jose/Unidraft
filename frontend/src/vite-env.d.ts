/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Endereço da API. Padrão: /api (repassado pelo Vite ou pelo servidor web). */
  readonly VITE_API_URL?: string;
}
