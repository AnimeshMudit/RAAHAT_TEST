import type bundledHelplines from './helplines.json'

export type Helplines = typeof bundledHelplines

function CallLink({ number }: { number: string }) {
  return <a href={`tel:${number.replace(/\D/g, '')}`}>{number}</a>
}

export function HelplineList({ data }: { data: Helplines }) {
  return (
    <ul className="helplines">
      {data.helplines.map((h) => (
        <li key={h.name}>
          <strong>{h.name}</strong>{' '}
          {h.numbers.map((n, i) => (
            <span key={n}>{i > 0 && ' or '}<CallLink number={n} /></span>
          ))}{' '}
          ({h.hours})
        </li>
      ))}
      <li><strong>Immediate danger</strong> <CallLink number={data.emergency} /></li>
    </ul>
  )
}

/** Shows **bold** as bold and turns known helpline numbers into call links. */
export function RichText({ text, data }: { text: string; data: Helplines }) {
  const numbers = [...data.helplines.flatMap((h) => h.numbers), data.emergency]
  const pattern = new RegExp(`(\\*\\*.+?\\*\\*|(?<![\\d-])(?:${numbers.join('|')})(?![\\d-]))`)
  return text.split(pattern).map((part, i) => {
    if (i % 2 === 0) return part
    return part.startsWith('**') ? <strong key={i}>{part.slice(2, -2)}</strong> : <CallLink key={i} number={part} />
  })
}
