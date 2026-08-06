import { useEffect, useState } from 'react'

interface Props {
  label: string
}

// Cycles "label." -> "label.." -> "label..." so a slow request doesn't read as a frozen UI.
export default function LoadingDots({ label }: Props) {
  const [dots, setDots] = useState(1)

  useEffect(() => {
    const id = setInterval(() => setDots((d) => (d % 3) + 1), 400)
    return () => clearInterval(id)
  }, [])

  return (
    <span className="loading-dots">
      {label}
      {'.'.repeat(dots)}
    </span>
  )
}
