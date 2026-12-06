import { useEffect, useState } from 'react'
import { buscarPainel } from '../services/api.js'
import Mensagem from '../components/Mensagem.jsx'

export default function Painel() {
  const [ultimas, setUltimas] = useState([])
  const [indisponivel, setIndisponivel] = useState(false)

  useEffect(() => {
    let ativo = true

    async function atualizar() {
      try {
        const dados = await buscarPainel()
        if (ativo) {
          setUltimas(dados.ultimas)
          setIndisponivel(false)
        }
      } catch {
        if (ativo) setIndisponivel(true)
      }
    }

    atualizar()
    const timer = setInterval(atualizar, 3000)
    return () => {
      ativo = false
      clearInterval(timer)
    }
  }, [])

  return (
    <section aria-labelledby="titulo-painel">
      <h2 id="titulo-painel">Painel de chamadas</h2>

      {indisponivel && (
        <Mensagem tipo="erro">
          Painel temporariamente indisponível. Tentando reconectar...
        </Mensagem>
      )}

      {ultimas.length === 0 && !indisponivel && (
        <Mensagem tipo="info">Nenhuma senha chamada ainda.</Mensagem>
      )}

      <ul className="lista-painel" aria-live="polite">
        {ultimas.map((item, indice) => (
          <li key={item.senha_id} className={indice === 0 ? 'destaque' : ''}>
            <span className="numero-senha">{item.numero}</span>
            <span className="guiche">Guichê {item.guiche}</span>
          </li>
        ))}
      </ul>
    </section>
  )
}
