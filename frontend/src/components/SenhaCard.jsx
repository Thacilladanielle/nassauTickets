import { TIPOS } from '../utils/tipos'

export default function SenhaCard({ numero, tipo, destaque = false, children }) {
  return (
    <article className={`senha-card ${TIPOS[tipo].classe} ${destaque ? 'destaque' : ''}`}>
      <p className="senha-tipo">{TIPOS[tipo].nome}</p>
      <p className="senha-numero">{numero}</p>
      {children}
    </article>
  )
}
