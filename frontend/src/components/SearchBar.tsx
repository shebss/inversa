import { useState } from 'react'

interface Props {
  disabled: boolean
  onSearch: (query: string) => void
  onClear: () => void
  active: boolean
}

export default function SearchBar({ disabled, onSearch, onClear, active }: Props) {
  const [query, setQuery] = useState('')

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault()
    if (query.trim()) {
      onSearch(query.trim())
    }
  }

  const handleClear = () => {
    setQuery('')
    onClear()
  }

  return (
    <form className="search-bar" onSubmit={handleSubmit}>
      <input
        type="text"
        placeholder={disabled ? 'Pick a start and end point on the map first' : 'Try "goofiest animal" or "rarest bird"'}
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        disabled={disabled}
      />
      <button type="submit" disabled={disabled || !query.trim()}>
        Ask
      </button>
      {active && (
        <button type="button" onClick={handleClear} className="search-clear">
          Clear
        </button>
      )}
    </form>
  )
}
