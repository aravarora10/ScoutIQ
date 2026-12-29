import { useState } from 'react'

interface PlayerAvatarProps {
  name: string
  pos?: string | null
  photo?: { image_url: string; framing?: number[] | null }
  size?: 'sm' | 'md' | 'lg'

}

export function PlayerAvatar({
  name,
  pos,
  photo,
  size = 'md',

}: PlayerAvatarProps) {
  const imageUrl = photo?.image_url
  const [failed, setFailed] = useState('')
  const frame = 'portrait ' + size
  if (imageUrl && failed !== imageUrl) {
    const [scale, x, y] = photo?.framing ?? [1, 50, 0]
    return (
      <span className={frame}>
        <img src={imageUrl} loading="lazy" decoding="async" alt={name}
          onError={() => setFailed(imageUrl)}
          style={{ transform: `scale(${scale})`, transformOrigin: `${x}% ${y}%` }}
          className="h-full w-full object-cover object-top"
        />
      </span>
    )
  }

  return (
    <span role="img" aria-label={`${name} · photograph unavailable`}
      data-position={pos?.slice(0,2)} className={frame + ' silhouette'}>
      <svg aria-hidden viewBox="0 0 100 100">
        <path fill="#141c30" d="M36 47 35 59 12 70Q5 73 0 100H100Q95 73 88 70L65 59 64 47Z"/>
        <path fill="#27344d" d="M35 60 50 70 65 60 88 70 79 100H21L12 70Z"/>
        <path fill="currentColor" d="M39 58 38 50 34 43Q30 42 30 32L32 31Q28 13 40 10L42 7Q72 4 68 31L70 32Q70 42 66 43L62 50 61 58 50 66Z"/>
        <path fill="#485774" d="M50 56 61 50 61 58 50 66Z"/>
        <path stroke="currentColor" strokeWidth="2" fill="none" d="M35 60 50 70 65 60M11 73 25 68M89 73 75 68"/>
        <path fill="currentColor" d="M60 79H70L66 86H56Z"/>
      </svg>
    </span>
  )
}
