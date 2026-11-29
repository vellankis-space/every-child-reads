import type * as React from "react"

import { cn } from "@/lib/utils"

type Props = React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "secondary" }

/** Duolingo-style chunky CTA (3D bottom edge, presses in). Full-width by default. */
export function ChunkyButton({ className, variant = "primary", children, ...props }: Props) {
  return (
    <button
      type="button"
      className={cn("btn-chunky", variant === "secondary" && "btn-chunky-secondary", className)}
      {...props}
    >
      {children}
    </button>
  )
}
