import { useAuth } from '../hooks/useAuth'
import Login from '../pages/Login'
import Aviso from './Aviso'

// Mostra o conteúdo só para quem está logado (e, se informado, com o perfil certo).
export default function RotaProtegida({ perfis, children }) {
  const { usuario, carregando } = useAuth()

  if (carregando) return <p className="vazio">Verificando acesso…</p>
  if (!usuario) return <Login />
  if (perfis && !perfis.includes(usuario.perfil)) {
    return <Aviso>Você não tem permissão para acessar esta tela.</Aviso>
  }
  return children
}
