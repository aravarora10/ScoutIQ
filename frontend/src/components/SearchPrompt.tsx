import { ArrowRight, Loader2, Search } from 'lucide-react'
import { useState } from 'react'

interface Props {
  onSubmit: (query: string) => void
  loading?: boolean
  initialValue?: string
  compact?: boolean
}

export function SearchPrompt({ onSubmit, loading, initialValue = '', compact }: Props) {
  const [value, setValue] = useState(initialValue)
  const props = {
    'aria-label': 'Scouting request', value,
    disabled: loading, maxLength: 1000,
    placeholder: 'Describe a player, role or playing style…',
  }
  return <form className={compact ? 'search compact' : 'search'} onSubmit={event => {
    event.preventDefault()
    if (!loading && value.trim()) onSubmit(value.trim())
  }}>
    <Search size={19} aria-hidden />
    {compact ? <input {...props} onChange={e => setValue(e.target.value)} /> :
      <textarea {...props} rows={2} onChange={e => setValue(e.target.value)}
        onKeyDown={e => {
          if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
            e.preventDefault()
            e.currentTarget.form?.requestSubmit()
          }
        }} />}
    <button aria-label="Run scouting search" disabled={loading || !value.trim()}>
      {loading ? <Loader2 className="motion-safe:animate-spin" /> : <ArrowRight size={21} />}
    </button>
  </form>
}
