// Adapted from the free Trace primitive used by ReUI c-trace-2
// (https://ui.shadcn.com/r/styles/radix-nova/trace.json).
import type { ComponentProps } from 'react';

export function Trace(props: ComponentProps<'div'>) {
  return <div data-slot="trace" {...props} />;
}

export function TraceLine(props: ComponentProps<'span'>) {
  return <span data-slot="trace-line" {...props} />;
}

export function TraceTitle(props: ComponentProps<'span'>) {
  return <span data-slot="trace-title" {...props} />;
}
