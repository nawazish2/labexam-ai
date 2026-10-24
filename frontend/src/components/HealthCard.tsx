import { useQuery } from '@tanstack/react-query'
import { RefreshCw } from 'lucide-react'

import { Button } from '@/components/ui/button'
import { apiGet, type Check, type Health } from '@/lib/api'
import { cn } from '@/lib/utils'

type Status = Check | 'unreachable'

const LABEL: Record<Status, string> = { ok: 'Running', down: 'Down', unreachable: 'Unreachable' }

export function HealthCard() {
  const health = useQuery({
    queryKey: ['health'],
    queryFn: () => apiGet<Health>('/health'),
    refetchInterval: 10_000,
    retry: false,
  })

  const rows: { name: string; status: Status; detail?: string }[] = [
    { name: 'API', status: health.isError ? 'unreachable' : 'ok', detail: 'FastAPI' },
    { name: 'Database', status: health.data?.database ?? 'unreachable', detail: 'PostgreSQL' },
    {
      name: 'Code sandbox',
      status: health.data?.sandbox ?? 'unreachable',
      detail: health.data?.sandbox_version ? `go-judge ${health.data.sandbox_version}` : 'go-judge',
    },
  ]

  return (
    <section className="rounded-2xl border bg-card p-6 shadow-xs">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="font-semibold">System status</h2>
          <p className="mt-1 text-sm text-muted-foreground">Checked every 10 seconds</p>
        </div>
        <Button
          variant="ghost"
          size="icon"
          aria-label="Check again"
          onClick={() => health.refetch()}
          disabled={health.isFetching}
          className="-mt-1 -mr-2 text-muted-foreground"
        >
          <RefreshCw className={health.isFetching ? 'animate-spin' : undefined} />
        </Button>
      </div>
      {health.isPending ? (
        <p className="mt-5 text-sm text-muted-foreground">Checking…</p>
      ) : (
        <ul className="mt-4 divide-y">
          {rows.map((row) => (
            <li key={row.name} className="flex items-center justify-between gap-4 py-3 text-sm">
              <span>
                {row.name}
                <span className="ml-2 text-muted-foreground">{row.detail}</span>
              </span>
              <span
                className={cn(
                  'flex items-center gap-2 font-medium',
                  row.status === 'ok' ? 'text-success' : 'text-destructive',
                )}
              >
                <span className="relative flex size-2">
                  {row.status === 'ok' && (
                    <span className="absolute inset-0 rounded-full bg-current opacity-60 motion-safe:animate-ping" />
                  )}
                  <span className="relative size-2 rounded-full bg-current" />
                </span>
                {LABEL[row.status]}
              </span>
            </li>
          ))}
        </ul>
      )}
      {health.isError && (
        <p className="mt-3 text-sm text-muted-foreground">
          Start the backend with <code className="font-mono">docker compose up -d</code>, then
          check again.
        </p>
      )}
    </section>
  )
}
