import { useEffect, useState } from 'react'

// Chama `carregar` agora e a cada `intervalo` ms.
// Em caso de falha, mantém os últimos dados e informa o erro.
export function usePolling(carregar, intervalo = 3000) {
  const [dados, setDados] = useState(null)
  const [erro, setErro] = useState(null)

  useEffect(() => {
    let ativo = true

    async function ciclo() {
      try {
        const resultado = await carregar()
        if (ativo) {
          setDados(resultado)
          setErro(null)
        }
      } catch (e) {
        if (ativo) setErro(e.message)
      }
    }

    ciclo()
    const id = setInterval(ciclo, intervalo)
    return () => {
      ativo = false
      clearInterval(id)
    }
  }, [carregar, intervalo])

  return { dados, erro }
}
