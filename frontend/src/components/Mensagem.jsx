// Mensagem de erro, aviso ou carregamento (com papel adequado para leitores de tela).
export default function Mensagem({ tipo = 'info', children }) {
  const papel = tipo === 'erro' ? 'alert' : 'status'
  return (
    <p className={`mensagem mensagem-${tipo}`} role={papel}>
      {children}
    </p>
  )
}
