// An address the app doesn't know: an old link or a typo. Says so, instead of quietly going home.

import { Link } from 'react-router'

import { Button, Card, Page, Wordmark } from '@/components/paper'

export function NotFoundPage() {
  return (
    <Page>
      <header className="flex items-center border-b-[3px] border-double border-ink pt-[22px] pb-[18px]">
        <Wordmark to="/" />
      </header>
      <main className="flex flex-1 items-center justify-center py-16">
        <Card lift="hero" className="flex max-w-[560px] flex-col gap-4 p-8 sm:p-12">
          <span className="paper-cap">Error 404</span>
          <h1 className="m-0 text-[40px] leading-[1.1] font-medium tracking-[-0.02em]">This page isn’t here.</h1>
          <p className="m-0 text-lg leading-normal text-muted">
            The link may be old, or mistyped. Your exams and marks are safe.
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            <Button asChild>
              <Link to="/login">Go to sign in</Link>
            </Button>
            <Button asChild variant="secondary">
              <Link to="/">Home page</Link>
            </Button>
          </div>
        </Card>
      </main>
    </Page>
  )
}
