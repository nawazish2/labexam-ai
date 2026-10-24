import { useQuery } from '@tanstack/react-query'
import { RefreshCw } from 'lucide-react'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { apiGet, type Check, type Health } from '@/lib/api'

function StatusBadge({ check }: { check: Check | 'unreachable' }) {
  return (
    <Badge variant={check === 'ok' ? 'success' : 'destructive'}>
      {check === 'ok' ? 'Running' : check === 'down' ? 'Down' : 'Unreachable'}
    </Badge>
  )
}

export function HealthCard() {
  const health = useQuery({
    queryKey: ['health'],
    queryFn: () => apiGet<Health>('/health'),
    refetchInterval: 10_000,
    retry: false,
  })

  const api: Check | 'unreachable' = health.isError ? 'unreachable' : 'ok'
  const rows: { name: string; check: Check | 'unreachable'; detail?: string }[] = [
    { name: 'API (FastAPI)', check: api },
    { name: 'Database (PostgreSQL)', check: health.data?.database ?? 'unreachable' },
    {
      name: 'Code sandbox (go-judge)',
      check: health.data?.sandbox ?? 'unreachable',
      detail: health.data?.sandbox_version ?? undefined,
    },
  ]

  return (
    <Card>
      <CardHeader className="grid-cols-[1fr_auto]">
        <div className="grid gap-1.5">
          <CardTitle>System status</CardTitle>
          <CardDescription>Checked every 10 seconds through /api/health</CardDescription>
        </div>
        <Button
          variant="outline"
          size="icon"
          aria-label="Check again"
          onClick={() => health.refetch()}
          disabled={health.isFetching}
        >
          <RefreshCw className={health.isFetching ? 'animate-spin' : undefined} />
        </Button>
      </CardHeader>
      <CardContent>
        {health.isPending ? (
          <p className="text-sm text-muted-foreground">Checking...</p>
        ) : (
          <ul className="divide-y">
            {rows.map((row) => (
              <li key={row.name} className="flex items-center justify-between gap-4 py-2.5">
                <span className="text-sm">
                  {row.name}
                  {row.detail && (
                    <span className="ml-2 text-muted-foreground">{row.detail}</span>
                  )}
                </span>
                <StatusBadge check={row.check} />
              </li>
            ))}
          </ul>
        )}
        {health.isError && (
          <p className="mt-3 text-sm text-muted-foreground">
            Start the backend with <code>docker compose up -d</code>, then press refresh.
          </p>
        )}
      </CardContent>
    </Card>
  )
}
