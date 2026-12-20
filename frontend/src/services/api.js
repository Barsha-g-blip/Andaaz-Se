
const API_URL = (
  import.meta.env.VITE_API_URL || 'http://127.0.0.1:5000'
).replace(/\/$/, '')

export async function checkBackend() {
  const response = await fetch(`${API_URL}/api/health`)
  if (!response.ok) throw new Error('Backend connection failed')
  return await response.json()
}

export async function processRecording(blob, languageCode) {
  const formData = new FormData()
  formData.append('media', blob, 'recipe-recording.webm')
  formData.append('language', languageCode)

  const response = await fetch(`${API_URL}/api/process`, {
    method: 'POST',
    body: formData,
  })

  const data = await response.json()
  if (!response.ok) throw new Error(data.error || 'Upload failed')
  return data
}

export async function pollResult(jobId, onUpdate, intervalMs = 3000) {
  for (;;) {
    const response = await fetch(`${API_URL}/api/result/${jobId}`)
    const data = await response.json()

    if (!response.ok) {
      throw new Error(data.error || 'Could not fetch result')
    }

    onUpdate(data)

    if (data.status === 'done') return data
    if (data.status === 'error') {
      throw new Error(data.error || 'Processing failed')
    }

    await new Promise((resolve) => setTimeout(resolve, intervalMs))
  }
}

export async function generateRecipeFromTranscript(transcript) {
  const response = await fetch(`${API_URL}/api/recipe-from-transcript`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ transcript }),
  })

  const data = await response.json()

  if (!response.ok) {
    throw new Error(data.error || 'Recipe generation failed')
  }

  return data
}
