async function request(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...options.headers,
    },
  })

  const data = await response.json().catch(() => ({}))
  if (!response.ok) {
    throw new Error(data.error || `Request failed (${response.status})`)
  }

  return data
}

export function searchWorks({ title, genre, type, status, page = 1 }) {
  const params = new URLSearchParams({ title, page_num: page })
  if (genre) params.set('genre', genre)
  if (type) params.set('type', type)
  if (status) params.set('status', status)

  return request(`/api/works?${params}`)
}

export function getLookups() {
  return Promise.all([
    request('/api/genres'),
    request('/api/types'),
    request('/api/statuses'),
  ]).then(([genres, types, statuses]) => ({ genres, types, statuses }))
}

export function createDiscoveryJob(title) {
  return request('/api/discovery-jobs', {
    method: 'POST',
    body: JSON.stringify({ title }),
  })
}

export function getDiscoveryJob(jobId) {
  return request(`/api/discovery-jobs/${encodeURIComponent(jobId)}`)
}

export function getWorkDetails(workId) {
  return request(`/api/works/${workId}`)
}
