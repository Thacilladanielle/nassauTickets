import { useState } from 'react'
import { emitirSenha } from '../services/api.js'
import Mensagem from '../components/Mensagem.jsx'

const OPCOES = [
  { tipo: 'SP', rotulo: 'Prioritária', detalhe: 'Idosos, gestantes e pessoas com deficiência' },
  { tipo: 'SG', rotulo: 'Geral', detalhe: 'Atendimento geral' },
  { tipo: 'SE', rotulo: 'Retirada de Exames', detalhe: 'Somente retirada de resultados' },
]

export default function Totem() {
  const [senha, setSenha] = useState(null)
  const [carregando, setCarregando] = useState(false)
  const [erro, setErro] = useState('')

  async function emitir(tipo) {
    setCarregando(true)
    setErro('')
    try {
      setSenha(await emitirSenha(tipo))
    } catch (e) {
      setSenha(null)
      setErro(e.message)
    } finally {
      setCarregando(false)
    }
  }

  return (
    <section aria-labelledby="titulo-totem">
      <h2 id="titulo-totem">Retire sua senha</h2>

      <div className="opcoes">
        {OPCOES.map((opcao) => (
          <button
            key={opcao.tipo}
            className={`botao-grande tipo-${opcao.tipo}`}
            onClick={() => emitir(opcao.tipo)}
            disabled={carregando}
          >
            <strong>{opcao.rotulo}</strong>
            <span>{opcao.detalhe}</span>
          </button>
        ))}
      </div>

      {carregando && <Mensagem tipo="info">Emitindo senha...</Mensagem>}
      {erro && <Mensagem tipo="erro">{erro}</Mensagem>}

      {senha && (
        <div className="cartao-senha" role="status">
          <p>Sua senha</p>
          <p className="numero-senha">{senha.numero}</p>
          <p>Aguarde ser chamado no painel.</p>
        </div>
      )}
    </section>
  )
}
