import { useEffect, useState } from 'react'
import { api } from '../services/api'
import { usePolling } from '../hooks/usePolling'
import { useAuth } from '../hooks/useAuth'
import { falarChamada } from '../utils/audio'
import { ler, gravar } from '../utils/armazenamento'
import { TIPOS } from '../utils/tipos'
import Aviso from '../components/Aviso'
import SenhaCard from '../components/SenhaCard'

export default function Atendente() {
  const { usuario } = useAuth()
  // O estado salvo é separado por usuário: cada atendente retoma o seu.
  const chave = `nassau.atendente.${usuario.id}`
  const [guicheId, setGuicheId] = useState(() => ler(chave)?.guicheId ?? '')
  const [senha, setSenha] = useState(() => ler(chave)?.senha ?? null)
  const [guiches, setGuiches] = useState([])
  const [erro, setErro] = useState(null)
  const [aviso, setAviso] = useState(null)
  const [ocupado, setOcupado] = useState(false)
  const { dados: fila } = usePolling(api.fila, 3000)

  useEffect(() => {
    api.guiches().then(setGuiches).catch((e) => setErro(e.message))
  }, [])

  useEffect(() => {
    gravar(chave, { guicheId, senha })
  }, [chave, guicheId, senha])

  // Executa uma ação da API e atualiza a tela conforme o resultado.
  async function executar(acao, { nova = false, falar = false, concluir = null } = {}) {
    setOcupado(true)
    setErro(null)
    setAviso(null)
    try {
      const resultado = await acao()
      if (falar) falarChamada(resultado)
      if (concluir) {
        setSenha(null)
        setAviso(concluir(resultado))
      } else {
        setSenha((atual) => (nova ? resultado : { ...atual, ...resultado }))
      }
    } catch (e) {
      setErro(e.message)
    } finally {
      setOcupado(false)
    }
  }

  const chamarProxima = () =>
    executar(() => api.chamarProxima(Number(guicheId)), { nova: true, falar: true })
  const chamarNovamente = () =>
    executar(() => api.chamarNovamente(senha.id), { falar: true })
  const iniciar = () => executar(() => api.iniciar(senha.id))
  const finalizar = () =>
    executar(() => api.finalizar(senha.id), {
      concluir: (r) => `Atendimento da senha ${r.numero} finalizado.`,
    })
  const naoCompareceu = () =>
    executar(() => api.naoCompareceu(senha.id), {
      concluir: (r) => `Senha ${r.numero} registrada como não compareceu.`,
    })

  return (
    <section aria-labelledby="titulo-atendente">
      <h1 id="titulo-atendente">Atendimento</h1>

      <div className="campo">
        <label htmlFor="guiche">Guichê</label>
        <select
          id="guiche"
          value={guicheId}
          onChange={(e) => setGuicheId(e.target.value)}
          disabled={Boolean(senha)}
        >
          <option value="">Selecione o guichê</option>
          {guiches.map((g) => (
            <option key={g.id} value={g.id}>
              Guichê {g.numero}
            </option>
          ))}
        </select>
      </div>

      {fila && (
        <dl className="fila" aria-label="Senhas aguardando">
          {Object.entries(fila.aguardando).map(([tipo, total]) => (
            <div key={tipo} className={`fila-item ${TIPOS[tipo].classe}`}>
              <dt>{TIPOS[tipo].nome}</dt>
              <dd>{total}</dd>
            </div>
          ))}
        </dl>
      )}

      {erro && <Aviso>{erro}</Aviso>}
      {aviso && <Aviso tipo="info">{aviso}</Aviso>}

      {!senha && (
        <button
          type="button"
          className="botao primario"
          onClick={chamarProxima}
          disabled={!guicheId || ocupado}
        >
          Chamar próxima senha
        </button>
      )}

      {senha && (
        <>
          <SenhaCard numero={senha.numero} tipo={senha.tipo} destaque>
            <p className="senha-ajuda">
              {senha.estado === 'CHAMADA' && 'Chamada 1 de 2. Aguardando o cliente.'}
              {senha.estado === 'CHAMADA_NOVAMENTE' && 'Chamada 2 de 2. Se o cliente não vier, registre.'}
              {senha.estado === 'EM_ATENDIMENTO' && 'Em atendimento.'}
            </p>
          </SenhaCard>

          <div className="acoes">
            {senha.estado === 'CHAMADA' && (
              <button type="button" className="botao" onClick={chamarNovamente} disabled={ocupado}>
                Chamar novamente
              </button>
            )}
            {(senha.estado === 'CHAMADA' || senha.estado === 'CHAMADA_NOVAMENTE') && (
              <button type="button" className="botao primario" onClick={iniciar} disabled={ocupado}>
                Iniciar atendimento
              </button>
            )}
            {senha.estado === 'CHAMADA_NOVAMENTE' && (
              <button type="button" className="botao perigo" onClick={naoCompareceu} disabled={ocupado}>
                Cliente não compareceu
              </button>
            )}
            {senha.estado === 'EM_ATENDIMENTO' && (
              <button type="button" className="botao primario" onClick={finalizar} disabled={ocupado}>
                Finalizar atendimento
              </button>
            )}
          </div>
        </>
      )}
    </section>
  )
}
