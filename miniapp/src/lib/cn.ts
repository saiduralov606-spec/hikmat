/** Shartli class nomlarini birlashtirish: cn('a', ok && 'b') */
export function cn(...parts: Array<string | false | null | undefined>): string {
  return parts.filter(Boolean).join(' ')
}
