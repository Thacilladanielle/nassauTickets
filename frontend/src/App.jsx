import { useEffect, useState } from 'react'
import Totem from './pages/Totem'
import Painel from './pages/Painel'
import Atendente from './pages/Atendente'
import Relatorios from './pages/Relatorios'
import AuthProvider from './contexts/AuthProvider'
import RotaProtegida from './components/RotaProtegida'
import { useAuth } from './hooks/useAuth'

const AtendenteProtegido = () => (
  <RotaProtegida>
    <Atendente />
  </RotaProtegida>
)

const RelatoriosProtegido = () => (
  <RotaProtegida perfis={['GESTOR']}>
    <Relatorios />
  </RotaProtegida>
)

const PAGINAS = {
  totem: { titulo: 'Totem', Componente: Totem },
  painel: { titulo: 'Painel', Componente: Painel },
  atendente: { titulo: 'Atendente', Componente: AtendenteProtegido },
  relatorios: { titulo: 'Relatórios', Componente: RelatoriosProtegido, soGestor: true },
}

// A tela é escolhida pelo endereço (#totem, #painel, #atendente, #relatorios),
// assim o painel pode ficar aberto em outra janela ou monitor.
function paginaDoEndereco() {
  const nome = window.location.hash.replace('#', '')
  return PAGINAS[nome] ? nome : 'totem'
}

function Estrutura() {
  const { usuario, sair } = useAuth()
  const [pagina, setPagina] = useState(paginaDoEndereco)

  useEffect(() => {
    const atualizar = () => setPagina(paginaDoEndereco())
    window.addEventListener('hashchange', atualizar)
    return () => window.removeEventListener('hashchange', atualizar)
  }, [])

  const { Componente } = PAGINAS[pagina]

  return (
    <>
      <header className="topo">
        <p className="marca">nassauTickets</p>
        <nav aria-label="Telas do sistema">
          {Object.entries(PAGINAS)
            .filter(([, { soGestor }]) => !soGestor || usuario?.perfil === 'GESTOR')
            .map(([nome, { titulo }]) => (
            <a
              key={nome}
              href={`#${nome}`}
              aria-current={nome === pagina ? 'page' : undefined}
            >
              {titulo}
            </a>
            ))}
        </nav>
        {usuario && (
          <div className="topo-usuario">
            <span>
              {usuario.nome} ({usuario.perfil === 'GESTOR' ? 'gestor' : 'atendente'})
            </span>
            <button type="button" onClick={sair}>
              Sair
            </button>
          </div>
        )}
      </header>
      <main className="conteudo">
        <Componente />
      </main>
    </>
  )
}

export default function App() {
  return (
    <AuthProvider>
      <Estrutura />
    </AuthProvider>
  )
}
