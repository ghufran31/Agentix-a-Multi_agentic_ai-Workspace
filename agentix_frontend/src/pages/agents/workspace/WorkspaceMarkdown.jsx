import { Fragment } from "react"

const inlinePattern = /(`[^`\n]+`|\*\*[^*\n]+\*\*|\*[^*\n]+\*|\[[^\]\n]+\]\([^)\s]+\))/g
const blockStart = /^(?:```|#{1,6}\s|[-*+]\s|\d+\.\s|>\s?)/

function inline(text) {
  return text.split(inlinePattern).map((piece, index) => {
    if (piece.startsWith("`") && piece.endsWith("`") && piece.length > 2) {
      return <code key={index}>{piece.slice(1, -1)}</code>
    }
    if (piece.startsWith("**") && piece.endsWith("**") && piece.length > 4) {
      return <strong key={index}>{piece.slice(2, -2)}</strong>
    }
    if (piece.startsWith("*") && piece.endsWith("*") && piece.length > 2) {
      return <em key={index}>{piece.slice(1, -1)}</em>
    }
    const match = piece.match(/^\[([^\]]+)\]\((https?:\/\/[^)]+)\)$/i)
    if (match) {
      return <a key={index} href={match[2]} target="_blank" rel="noreferrer">{match[1]}</a>
    }
    return <Fragment key={index}>{piece}</Fragment>
  })
}

function cells(line) {
  return line.trim().replace(/^\||\|$/g, "").split("|").map((cell) => cell.trim())
}

function isTable(lines, index) {
  const next = lines[index + 1]
  return Boolean(lines[index]?.includes("|") && next?.includes("|") && cells(next).every((cell) => /^:?-{3,}:?$/.test(cell)))
}

export function WorkspaceMarkdown({ content }) {
  const lines = content.replace(/\r\n?/g, "\n").split("\n")
  const blocks = []
  for (let index = 0; index < lines.length;) {
    const line = lines[index]
    const key = index
    index += 1
    if (!line.trim()) continue

    if (line.startsWith("```")) {
      const code = []
      while (index < lines.length && !lines[index].startsWith("```")) code.push(lines[index++])
      if (index < lines.length) index += 1
      blocks.push(<pre key={key}><code>{code.join("\n")}</code></pre>)
      continue
    }

    const heading = line.match(/^(#{1,6})\s+(.*)$/)
    if (heading) {
      const Heading = `h${Math.min(heading[1].length + 2, 6)}`
      blocks.push(<Heading key={key}>{inline(heading[2])}</Heading>)
      continue
    }

    if (isTable(lines, key)) {
      const headers = cells(line)
      const rows = []
      index += 1
      while (lines[index]?.includes("|")) rows.push(cells(lines[index++]))
      blocks.push(
        <div className="aw-table" key={key}>
          <table>
            <thead><tr>{headers.map((cell, column) => <th key={column} scope="col">{inline(cell)}</th>)}</tr></thead>
            <tbody>{rows.map((row, number) => (
              <tr key={number}>{headers.map((_, column) => <td key={column}>{inline(row[column] ?? "")}</td>)}</tr>
            ))}</tbody>
          </table>
        </div>,
      )
      continue
    }

    const list = line.match(/^([-*+]|\d+\.)\s+(.*)$/)
    if (list) {
      const ordered = /\d/.test(list[1])
      const pattern = ordered ? /^\d+\.\s+(.*)$/ : /^[-*+]\s+(.*)$/
      const items = [list[2]]
      while (index < lines.length) {
        const next = lines[index].match(pattern)
        if (!next) break
        items.push(next[1])
        index += 1
      }
      const List = ordered ? "ol" : "ul"
      blocks.push(<List key={key}>{items.map((item, itemIndex) => <li key={itemIndex}>{inline(item)}</li>)}</List>)
      continue
    }

    if (line.startsWith(">")) {
      blocks.push(<blockquote key={key}>{inline(line.replace(/^>\s?/, ""))}</blockquote>)
      continue
    }

    const paragraph = [line]
    while (lines[index]?.trim() && !blockStart.test(lines[index]) && !isTable(lines, index)) {
      paragraph.push(lines[index++])
    }
    blocks.push(<p key={key}>{inline(paragraph.join("\n"))}</p>)
  }
  return <div className="aw-markdown">{blocks}</div>
}
