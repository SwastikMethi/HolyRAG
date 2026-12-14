import { Fragment } from 'react'

export function sourceLink(url) {
  try {
    const target = new URL(url)
    return ['http:', 'https:'].includes(target.protocol) ? target.href : undefined
  } catch {
    return undefined
  }
}

export function AnswerText({ answer, citations }) {
  return answer.split(/\n{2,}/).map((paragraph, index) => (
    <p key={index}>{paragraph.split(/(\[\d+\]|\*\*[^*\n]+\*\*)/g).map((piece, pos) => {
      const number = /^\[(\d+)\]$/.exec(piece)?.[1]
      const citation = number && citations.find((entry) => entry.number === Number(number))
      const href = citation && sourceLink(citation.urls?.[0])
      if (href) {
        return <a className="citation-marker" key={pos} href={href} title={citation.reference}
          target="_blank" rel="noreferrer" aria-label={citation.reference}>{number}</a>
      }
      return piece.startsWith('**') && piece.endsWith('**')
        ? <strong key={pos}>{piece.slice(2, -2)}</strong>
        : <Fragment key={pos}>{piece}</Fragment>
    })}</p>
  ))
}
