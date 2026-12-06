// Comunicação com o backend. Todas as chamadas passam pelo proxy do Vite (/api).
const BASE = '/api'

async function requisicao(caminho, opcoes = {}) {
  let resposta
  try {
    resposta = await fetch(BASE + caminho, {
      headers: { 'Content-Type': 'application/json' },
      ...opcoes,
    })
  } catch {
    throw new Error('Não foi possível conectar ao servidor. Verifique se o backend está em execução.')
  }

  let dados = null
  try {
    dados = await resposta.json()
  } catch {
    dados = null
  }

  if (!resposta.ok) {
    throw new Error(dados?.erro || 'Serviço indisponível no momento.')
  }
  return dados
}

const post = (caminho, corpo) =>
  requisicao(caminho, { method: 'POST', body: JSON.stringify(corpo || {}) })

export const emitirSenha = (tipo) => post('/senhas', { tipo })
export const buscarPainel = () => requisicao('/painel')
export const buscarFila = () => requisicao('/fila')
export const buscarGuiches = () => requisicao('/guiches')
export const chamarProxima = (guicheId) => post('/chamadas/proxima', { guiche_id: guicheId })
export const chamarNovamente = (senhaId) => post(`/senhas/${senhaId}/chamar-novamente`)
export const iniciarAtendimento = (senhaId) => post(`/senhas/${senhaId}/iniciar`)
export const finalizarAtendimento = (senhaId) => post(`/senhas/${senhaId}/finalizar`)
export const marcarNaoCompareceu = (senhaId) => post(`/senhas/${senhaId}/nao-compareceu`)
