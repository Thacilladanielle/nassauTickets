import { useEffect, useState } from 'react'
import { AuthContext } from './AuthContext'
import { api, definirToken, obterToken, registrarSessaoExpirada } from '../services/api'

export default function AuthProvider({ children }) {
  const [usuario, setUsuario] = useState(null)
  // Se há token salvo, confirma com o servidor antes de mostrar as telas.
  const [carregando, setCarregando] = useState(() => Boolean(obterToken()))

  useEffect(() => {
    registrarSessaoExpirada(() => setUsuario(null))
    if (!obterToken()) return
    api
      .me()
      .then(setUsuario)
      .catch(() => definirToken(null))
      .finally(() => setCarregando(false))
  }, [])

  async function entrar(login, senha) {
    const resposta = await api.login(login, senha)
    definirToken(resposta.token)
    setUsuario(resposta.usuario)
  }

  function sair() {
    definirToken(null)
    setUsuario(null)
  }

  return (
    <AuthContext.Provider value={{ usuario, carregando, entrar, sair }}>
      {children}
    </AuthContext.Provider>
  )
}
