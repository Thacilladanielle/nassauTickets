import { useState } from 'react'
import { useAuth } from '../hooks/useAuth'
import Aviso from '../components/Aviso'

export default function Login() {
  const { entrar } = useAuth()
  const [login, setLogin] = useState('')
  const [senha, setSenha] = useState('')
  const [erro, setErro] = useState(null)
  const [enviando, setEnviando] = useState(false)

  async function enviar(evento) {
    evento.preventDefault()
    setEnviando(true)
    setErro(null)
    try {
      await entrar(login, senha)
    } catch (e) {
      setErro(e.message)
      setEnviando(false)
    }
  }

  return (
    <section aria-labelledby="titulo-login" className="login">
      <h1 id="titulo-login">Entrar</h1>
      <p className="subtitulo">Acesso restrito aos atendentes do laboratório.</p>

      {erro && <Aviso>{erro}</Aviso>}

      <form onSubmit={enviar}>
        <div className="campo">
          <label htmlFor="login">Usuário</label>
          <input
            id="login"
            type="text"
            autoComplete="username"
            value={login}
            onChange={(e) => setLogin(e.target.value)}
            required
          />
        </div>
        <div className="campo">
          <label htmlFor="senha">Senha</label>
          <input
            id="senha"
            type="password"
            autoComplete="current-password"
            value={senha}
            onChange={(e) => setSenha(e.target.value)}
            required
          />
        </div>
        <button type="submit" className="botao primario" disabled={enviando}>
          {enviando ? 'Entrando…' : 'Entrar'}
        </button>
      </form>
    </section>
  )
}
