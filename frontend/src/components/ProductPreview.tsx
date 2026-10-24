import { Check, Mic, X } from 'lucide-react'

import { cn } from '@/lib/utils'

// A still picture of one student's exam for the landing page, drawn with the app's own styles
// so it stays sharp and follows light and dark. The story matches the design canvas: Simran's
// code keeps the values in an int, so the test with values near 10^18 fails, and the viva asks
// about exactly that.

const CODE = `#include <bits/stdc++.h>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<int> a(n);
    for (auto &x : a) cin >> x;
    sort(a.begin(), a.end());
    a.erase(unique(a.begin(), a.end()), a.end());
    if (a.size() < 2) cout << -1;
    else cout << a[1];
}`

// VS Code's dark theme colours, which the exam editor uses too
const TOKEN = /(#include.*|\b(?:int|auto|using|namespace)\b|\b(?:if|else)\b|\b(?:vector|std)\b|\b(?:main|sort|unique|begin|end|erase|size)\b|\b(?:cin|cout)\b|\b\d+\b)/
const COLOURS: [RegExp, string][] = [
  [/^#include/, 'text-[#c586c0]'],
  [/^(?:int|auto|using|namespace)$/, 'text-[#569cd6]'],
  [/^(?:if|else)$/, 'text-[#c586c0]'],
  [/^(?:vector|std)$/, 'text-[#4ec9b0]'],
  [/^(?:cin|cout)$/, 'text-[#9cdcfe]'],
  [/^\d+$/, 'text-[#b5cea8]'],
  [/./, 'text-[#dcdcaa]'],
]

function highlight(line: string) {
  return line.split(TOKEN).map((part, index) => {
    const colour = index % 2 ? COLOURS.find(([pattern]) => pattern.test(part))?.[1] : undefined
    return colour ? (
      <span key={index} className={colour}>
        {part}
      </span>
    ) : (
      part
    )
  })
}

const TESTS = [true, true, true, true, true, true, false, true, true, true]

export function ProductPreview() {
  return (
    <div className="rounded-2xl border bg-card/60 p-1.5 shadow-2xl shadow-brand/10 ring-1 ring-foreground/5 backdrop-blur sm:p-2">
      <div className="overflow-hidden rounded-xl border bg-card text-left">
        <div className="flex items-center gap-3 border-b px-4 py-2.5 text-xs">
          <div className="flex gap-1.5" aria-hidden="true">
            <span className="size-2.5 rounded-full bg-foreground/15" />
            <span className="size-2.5 rounded-full bg-foreground/15" />
            <span className="size-2.5 rounded-full bg-foreground/15" />
          </div>
          <span className="truncate font-medium">DS Lab: Practical Exam 1</span>
          <span className="hidden text-muted-foreground sm:inline">Seat C4 · Variant 7</span>
          <span className="ml-auto rounded-full bg-muted px-2 py-0.5 font-mono text-muted-foreground">
            38:12 left
          </span>
        </div>

        <div className="grid md:grid-cols-[1.35fr_1fr]">
          <pre className="overflow-x-auto bg-[#1e1e1e] py-4 font-mono text-[11px] leading-[1.7] text-[#d4d4d4] [color-scheme:dark] sm:text-xs">
            <code>
              {CODE.split('\n').map((line, index) => (
                <div key={index} className="flex">
                  <span className="w-9 shrink-0 pr-3 text-right text-[#6e7681] select-none">
                    {index + 1}
                  </span>
                  <span className="whitespace-pre">{highlight(line)}</span>
                </div>
              ))}
            </code>
          </pre>

          <div className="grid content-start gap-3 border-t bg-muted/40 p-4 md:border-t-0 md:border-l">
            <div className="rounded-lg border bg-card p-3">
              <div className="flex items-baseline justify-between text-xs">
                <span className="font-medium">Hidden tests</span>
                <span className="text-muted-foreground">9 of 10 passed</span>
              </div>
              <div className="mt-2.5 flex gap-1">
                {TESTS.map((passed, index) => (
                  <span
                    key={index}
                    className={cn(
                      'flex h-5 flex-1 items-center justify-center rounded',
                      passed ? 'bg-success/15 text-success' : 'bg-destructive/15 text-destructive',
                    )}
                  >
                    {passed ? <Check className="size-3" /> : <X className="size-3" />}
                  </span>
                ))}
              </div>
              <p className="mt-2 text-xs text-muted-foreground">
                Test 7, values near 10¹⁸: expected 3, got 2147483647
              </p>
            </div>

            <div className="rounded-lg border bg-card p-3">
              <div className="text-xs text-muted-foreground">Viva · question 2 of 3</div>
              <p className="mt-1 text-sm font-medium text-pretty">
                Your code keeps the values in <code className="font-mono text-[0.85em]">int</code>.
                What happens with values near 10¹⁸, and how would you fix it?
              </p>
              <div className="mt-3 flex items-center gap-2 rounded-md bg-brand-soft px-2.5 py-1.5 text-xs text-brand-soft-foreground">
                <Mic className="size-3.5" />
                <span className="font-medium">Answering out loud</span>
                <span className="ml-auto flex h-3.5 items-end gap-0.5" aria-hidden="true">
                  {[40, 80, 55, 100, 65, 30, 75, 45].map((height, index) => (
                    <span
                      key={index}
                      className="w-0.5 rounded-full bg-current"
                      style={{ height: `${height}%` }}
                    />
                  ))}
                </span>
                <span className="font-mono">0:14</span>
              </div>
            </div>

            <div className="flex items-center justify-between gap-3 rounded-lg border border-dashed px-3 py-2 text-xs">
              <span className="text-muted-foreground">Marks</span>
              <span className="font-medium">Tests 9/10 · Viva /10 · Teacher signs off</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
