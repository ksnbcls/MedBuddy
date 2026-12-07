/**
 * 测试环境兜底。
 *
 * Node 22+ 在全局暴露了实验性的 localStorage；未提供 --localstorage-file 时其值为 undefined，
 * 而 Vitest 的 jsdom 环境中 window 即 globalThis，这个空实现会遮蔽 jsdom 自带的 Storage。
 * 因此在缺失时补一个内存实现，保证主题持久化相关用例在 Node 24/26 下行为一致。
 */
function createMemoryStorage() {
  const map = new Map()

  return {
    get length() {
      return map.size
    },
    key(index) {
      return [...map.keys()][index] ?? null
    },
    getItem(key) {
      return map.has(String(key)) ? map.get(String(key)) : null
    },
    setItem(key, value) {
      map.set(String(key), String(value))
    },
    removeItem(key) {
      map.delete(String(key))
    },
    clear() {
      map.clear()
    },
  }
}

if (typeof globalThis.localStorage === 'undefined') {
  Object.defineProperty(globalThis, 'localStorage', {
    configurable: true,
    enumerable: false,
    value: createMemoryStorage(),
  })
}
