/**
 * 防抖与异步请求序号防竞态工具
 */

export function debounce<T extends (...args: never[]) => void>(
  fn: T,
  delayMs = 300,
): (...args: Parameters<T>) => void {
  let timer: ReturnType<typeof setTimeout> | null = null
  return (...args: Parameters<T>) => {
    if (timer) {
      clearTimeout(timer)
    }
    timer = setTimeout(() => {
      timer = null
      fn(...args)
    }, delayMs)
  }
}

export function createRequestSequencer() {
  let seq = 0
  return {
    next(): number {
      seq += 1
      return seq
    },
    isLatest(token: number): boolean {
      return token === seq
    },
  }
}
