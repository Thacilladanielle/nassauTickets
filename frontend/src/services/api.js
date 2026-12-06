// Camada de acesso à API REST do backend (JSON sobre fetch).
import { ler, gravar } from '../utils/armazenamento'

const BASE = '/api'
const CHAVE_TOKEN = 'nassau.token'

let token = ler(CHAVE_TOKEN)
let aoSessaoExpirar = () => {}

export const obterToken = () => token

export function definirToken(novo) {
  token = novo
  gravar(CHAVE_TOKEN, novo)
}

// Registra o que fazer quando o servidor recusar o token (sessão expirada).
export function registrarSessaoExpirada(funcao) {
  aoSessaoExpirar = funcao
}

async function requisitar(caminho, opcoes = {}) {
  const cabecalhos = { 'Content-Type': 'application/json' }
  if (token) cabecalhos.Authorization = `Bearer ${token}`

  let resposta
  try {
    resposta = await fetch(BASE + caminho, { headers: cabecalhos, ...opcoes })
  } catch {
    throw new Error('Sem conexão com o servidor. Verifique se o backend está em execução.')
  }

  let dados = null
  try {
    dados = await resposta.json()
  } catch {
    // resposta sem corpo JSON
  }

  if (!resposta.ok) {
    if (resposta.status === 401 && token && caminho !== '/login') {
      definirToken(null)
      aoSessaoExpirar()
    }
    throw new Error(dados?.erro ?? `O servidor respondeu com erro ${resposta.status}.`)
  }
  return dados
}

const post = (caminho, corpo) =>
  requisitar(caminho, { method: 'POST', body: JSON.stringify(corpo ?? {}) })

export const api = {
  saude: () => requisitar('/saude'),
  login: (login, senha) => post('/login', { login, senha }),
  me: () => requisitar('/me'),
  guiches: () => requisitar('/guiches'),
  fila: () => requisitar('/fila'),
  painel: () => requisitar('/painel'),
  emitirSenha: (tipo) => post('/senhas', { tipo }),
  chamarProxima: (guicheId) => post('/chamadas/proxima', { guiche_id: guicheId }),
  chamarNovamente: (senhaId) => post(`/senhas/${senhaId}/chamar-novamente`),
  iniciar: (senhaId) => post(`/senhas/${senhaId}/iniciar`),
  finalizar: (senhaId) => post(`/senhas/${senhaId}/finalizar`),
  naoCompareceu: (senhaId) => post(`/senhas/${senhaId}/nao-compareceu`),
  relatorioDiario: (data) => requisitar(`/relatorios/diario?data=${data}`),
  relatorioMensal: (mes) => requisitar(`/relatorios/mensal?mes=${mes}`),
}
