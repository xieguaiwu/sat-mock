// pack 发现与加载：GET /packs/index.json（由 sync 时生成）
export async function listPacks() {
  const res = await fetch('./packs/index.json', { cache: 'no-store' })
  if (!res.ok) return []
  return res.json()
}

export async function loadPack(packId) {
  const res = await fetch(`./packs/${encodeURIComponent(packId)}/pack.json`, { cache: 'no-store' })
  if (!res.ok) throw new Error(`pack ${packId} 加载失败: ${res.status}`)
  return res.json()
}
