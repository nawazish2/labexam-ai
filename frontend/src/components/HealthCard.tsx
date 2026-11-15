import { useQuery } from '@tanstack/react-query'
import { Box, Cpu, Database, Mic, ScanSearch, Server } from 'lucide-react'

import { Pill } from '@/components/Pill'
import { Panel } from '@/components/Surface'
import { apiGet, type Health } from '@/lib/api'
import { clockTime } from '@/lib/format'

type Status = 'ok' | 'down' | 'no_model' | 'off' | 'unknown'

const LABELS: Record<Status, { text: string; tone: 'green' | 'red' | 'orange' | 'grey' }> = {
  ok: { text: 'Running', tone: 'green' },
  down: { text: 'Down', tone: 'red' },
  no_model: { text: 'Model missing', tone: 'orange' },
  off: { text: 'Not installed', tone: 'grey' },
  unknown: { text: 'Unreachable', tone: 'red' },
}

/** The parts of LabExam AI and whether each is running, checked every 10 seconds. */
export function HealthCard() {
  const health = useQuery({
    queryKey: ['health'],
    queryFn: () => apiGet<Health>('/health'),
    refetchInterval: 10_000,
    retry: false,
  })
  const data = health.data
  const rows: { icon: typeof Server; name: string; detail: string; status: Status }[] = [
    { icon: Server, name: 'API', detail: 'FastAPI', status: health.isError ? 'unknown' : 'ok' },
    { icon: Database, name: 'Database', detail: 'PostgreSQL', status: data?.database ?? 'unknown' },
    {
      icon: Box,
      name: 'Code sandbox',
      detail: data?.sandbox_version ? `go-judge ${data.sandbox_version}` : 'go-judge',
      status: data?.sandbox ?? 'unknown',
    },
    { icon: Cpu, name: 'AI model', detail: data?.ollama_model ?? 'Ollama', status: data?.ollama ?? 'unknown' },
    { icon: Mic, name: 'Speech to text', detail: 'Whisper, for spoken viva answers', status: data?.speech ?? 'unknown' },
    { icon: ScanSearch, name: 'AI-code detector', detail: 'hints only', status: data?.detector ?? 'unknown' },
  ]
  return (
    <Panel aria-label="System">
      <div className="flex items-center px-[22px] pt-[18px] pb-3">
        <h2 className="text-lg font-semibold tracking-tight">System</h2>
        <span className="ml-auto text-13 text-tx3">
          {health.dataUpdatedAt ? `checked ${clockTime(new Date(health.dataUpdatedAt))}` : 'checking…'}
        </span>
      </div>
      <ul>
        {rows.map((row) => (
          <li key={row.name} className="flex items-center gap-3 border-t border-line px-[22px] py-3 text-sm">
            <row.icon className="size-4 text-tx3" />
            <span className="font-medium">{row.name}</span>
            <span className="truncate text-tx3">{row.detail}</span>
            <span className="ml-auto">
              {health.isPending ? <Pill tone="grey">…</Pill> : <Pill tone={LABELS[row.status].tone} dot>{LABELS[row.status].text}</Pill>}
            </span>
          </li>
        ))}
      </ul>
      {health.isError && (
        <p className="border-t border-line px-[22px] py-3 text-13 text-tx2">
          Start the server with <code className="mono">docker compose up -d</code>.
        </p>
      )}
    </Panel>
  )
}
