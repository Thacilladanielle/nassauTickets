import { useEffect, useState } from 'react'
import Totem from './pages/Totem.jsx'
import Painel from './pages/Painel.jsx'
import Atendente from './pages/Atendente.jsx'

const TELAS = {
  totem: { rotulo: 'Totem', componente: Totem },
  painel: { rotulo: 'Painel', componente: Painel },
  atendente: { rotulo: 'Atendente', componente: Atendente },
}

function telaDoHash() {
  const nome = window.location.hash.replace('#', '')
  return TELAS[nome] ? nome : 'totem'
}

function App() {
  const [tela, setTela] = useState(telaDoHash())

  useEffect(() => {
    const aoMudar = () => setTela(telaDoHash())
    window.addEventListener('hashchange', aoMudar)
    return () => window.removeEventListener('hashchange', aoMudar)
  }, [])

  const Pagina = TELAS[tela].componente

  return (
    <div className="container">
      <header>
        <h1>nassauTickets</h1>
        <p>Controle de Atendimento - Laboratório de Análises Clínicas</p>
        <nav aria-label="Telas do sistema">
          {Object.entries(TELAS).map(([nome, info]) => (
            <a
              key={nome}
              href={`#${nome}`}
              className={nome === tela ? 'ativo' : ''}
              aria-current={nome === tela ? 'page' : undefined}
            >
              {info.rotulo}
            </a>
          ))}
        </nav>
      </header>

      <main>
        <Pagina />
      </main>
    </div>
  )
}

export default App
