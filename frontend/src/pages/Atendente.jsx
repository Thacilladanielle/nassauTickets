import { useEffect, useState } from 'react'
import {
  buscarFila,
  buscarGuiches,
  chamarNovamente,
  chamarProxima,
  finalizarAtendimento,
  iniciarAtendimento,
  marcarNaoCompareceu,
} from '../services/api.js'
import { falarChamada } from '../utils/audio.js'
import Mensagem from '../components/Mensagem.jsx'

const ROTULOS_ESTADO = {
  CHAMADA: 'Chamada',
  CHAMADA_NOVAMENTE: 'Chamada novamente',
  EM_ATENDIMENTO: 'Em atendimento',
}

export default function Atendente() {
  const [guiches, setGuiches] = useState([])
  const [guicheId, setGuicheId] = useState('')
  const [atual, setAtual] = useState(null)
  const [fila, setFila] = useState(null)
  const [carregando, setCarregando] = useState(false)
  const [erro, setErro] = useState('')
  const [aviso, setAviso] = useState('')

  useEffect(() => {
    buscarGuiches()
      .then((lista) => {
        setGuiches(lista)
        if (lista.length > 0) setGuicheId(String(lista[0].id))
      })
      .catch((e) => setErro(e.message))
  }, [])

  useEffect(() => {
    let ativo = true

    async function atualizar() {
      try {
        const dados = await buscarFila()
        if (ativo) setFila(dados.aguardando)
      } catch {
        if (ativo) setFila(null)
      }
    }

    atualizar()
    const timer = setInterval(atualizar, 3000)
    return () => {
      ativo = false
      clearInterval(timer)
    }
  }, [])

  async function executar(acao) {
    setCarregando(true)
    setErro('')
    setAviso('')
    try {
      await acao()
    } catch (e) {
      setErro(e.message)
    } finally {
      setCarregando(false)
    }
  }

  function aoChamarProxima() {
    executar(async () => {
      const resposta = await chamarProxima(Number(guicheId))
      setAtual(resposta)
      falarChamada({
        tipo: resposta.tipo,
        numero: resposta.numero,
        guiche: resposta.guiche,
        ultimaChamada: false,
      })
    })
  }

  function aoChamarNovamente() {
    executar(async () => {
      const resposta = await chamarNovamente(atual.id)
      setAtual((anterior) => ({ ...anterior, estado: resposta.estado }))
      falarChamada({
        tipo: resposta.tipo,
        numero: resposta.numero,
        guiche: resposta.guiche,
        ultimaChamada: true,
      })
    })
  }

  function aoIniciar() {
    executar(async () => {
      const resposta = await iniciarAtendimento(atual.id)
      setAtual((anterior) => ({ ...anterior, estado: resposta.estado }))
    })
  }

  function aoNaoCompareceu() {
    executar(async () => {
      await marcarNaoCompareceu(atual.id)
      setAviso(`Senha ${atual.numero} marcada como não compareceu.`)
      setAtual(null)
    })
  }

  function aoFinalizar() {
    executar(async () => {
      await finalizarAtendimento(atual.id)
      setAviso(`Atendimento da senha ${atual.numero} finalizado.`)
      setAtual(null)
    })
  }

  const estado = atual?.estado

  return (
    <section aria-labelledby="titulo-atendente">
      <h2 id="titulo-atendente">Tela do atendente</h2>

      <div className="linha">
        <label htmlFor="guiche">Guichê</label>
        <select
          id="guiche"
          value={guicheId}
          onChange={(e) => setGuicheId(e.target.value)}
          disabled={atual !== null}
        >
          {guiches.map((g) => (
            <option key={g.id} value={g.id}>
              Guichê {g.numero}
            </option>
          ))}
        </select>
      </div>

      <p className="fila">
        {fila
          ? `Aguardando: ${fila.SP} prioritárias, ${fila.SE} exames, ${fila.SG} gerais`
          : 'Fila indisponível no momento.'}
      </p>

      <div className="acoes">
        <button onClick={aoChamarProxima} disabled={carregando || atual !== null || !guicheId}>
          Chamar próxima
        </button>
        <button onClick={aoChamarNovamente} disabled={carregando || estado !== 'CHAMADA'}>
          Chamar novamente
        </button>
        <button
          onClick={aoIniciar}
          disabled={carregando || (estado !== 'CHAMADA' && estado !== 'CHAMADA_NOVAMENTE')}
        >
          Iniciar atendimento
        </button>
        <button onClick={aoNaoCompareceu} disabled={carregando || estado !== 'CHAMADA_NOVAMENTE'}>
          Não compareceu
        </button>
        <button onClick={aoFinalizar} disabled={carregando || estado !== 'EM_ATENDIMENTO'}>
          Finalizar atendimento
        </button>
      </div>

      {carregando && <Mensagem tipo="info">Processando...</Mensagem>}
      {erro && <Mensagem tipo="erro">{erro}</Mensagem>}
      {aviso && <Mensagem tipo="info">{aviso}</Mensagem>}

      {atual && (
        <div className="cartao-senha" role="status">
          <p>Senha em atendimento</p>
          <p className="numero-senha">{atual.numero}</p>
          <p>
            Guichê {atual.guiche} - {ROTULOS_ESTADO[atual.estado] || atual.estado}
          </p>
        </div>
      )}
    </section>
  )
}
