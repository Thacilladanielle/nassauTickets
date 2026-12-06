import { useEffect, useState } from 'react'
import { api } from '../services/api'
import { TIPOS } from '../utils/tipos'
import Aviso from '../components/Aviso'
import SenhaCard from '../components/SenhaCard'

const OPCOES = [
  { tipo: 'SP', detalhe: 'Idosos, gestantes, lactantes e pessoas com deficiência' },
  { tipo: 'SG', detalhe: 'Coleta de exames e demais atendimentos' },
  { tipo: 'SE', detalhe: 'Retirada de resultados de exames' },
]

export default function Totem() {
  const [senha, setSenha] = useState(null)
  const [erro, setErro] = useState(null)
  const [emitindo, setEmitindo] = useState(false)

  // A senha some da tela depois de 15 segundos, para o próximo cliente.
  useEffect(() => {
    if (!senha) return
    const id = setTimeout(() => setSenha(null), 15000)
    return () => clearTimeout(id)
  }, [senha])

  async function emitir(tipo) {
    setEmitindo(true)
    setErro(null)
    try {
      setSenha(await api.emitirSenha(tipo))
    } catch (e) {
      setSenha(null)
      setErro(e.message)
    } finally {
      setEmitindo(false)
    }
  }

  return (
    <section aria-labelledby="titulo-totem">
      <h1 id="titulo-totem">Retire sua senha</h1>
      <p className="subtitulo">Escolha o tipo de atendimento e aguarde ser chamado no painel.</p>

      {erro && <Aviso>{erro}</Aviso>}

      <div className="totem-botoes">
        {OPCOES.map(({ tipo, detalhe }) => (
          <button
            key={tipo}
            type="button"
            className={`totem-botao ${TIPOS[tipo].classe}`}
            onClick={() => emitir(tipo)}
            disabled={emitindo}
          >
            <span className="totem-botao-nome">{TIPOS[tipo].nome}</span>
            <span className="totem-botao-detalhe">{detalhe}</span>
          </button>
        ))}
      </div>

      {senha && (
        <div className="totem-resultado" role="status">
          <h2>Sua senha</h2>
          <SenhaCard numero={senha.numero} tipo={senha.tipo} destaque>
            <p className="senha-ajuda">Guarde este número e aguarde a chamada no painel.</p>
          </SenhaCard>
        </div>
      )}
    </section>
  )
}
