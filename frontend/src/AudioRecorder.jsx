
import { useEffect, useRef, useState } from 'react'
import { generateRecipeFromTranscript, pollResult } from './services/api'

const languages = {
  Hindi: 'hi-IN',
  English: 'en-IN',
  Odia: 'or-IN',
}

const STAGE_TEXT = {
  uploading: 'Preparing your transcript…',
  transcribing: 'Listening to your voice…',
  analysing: 'Gemini is turning your words into a recipe…',
}

function fmt(sec) {
  const s = Math.max(0, Math.round(sec))
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}

function AudioRecorder({ onRecipe }) {
  const [recording, setRecording] = useState(false)
  const [mediaURL, setMediaURL] = useState('')
  const [hasVideo, setHasVideo] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [language, setLanguage] = useState('Hindi')
  const [transcript, setTranscript] = useState('')
  const [stage, setStage] = useState('')
  const [recipe, setRecipe] = useState(null)
  const [demo, setDemo] = useState(false)

  const mediaRecorder = useRef(null)
  const chunks = useRef([])
  const blobRef = useRef(null)
  const streamRef = useRef(null)
  const liveRef = useRef(null)
  const recognitionRef = useRef(null)
  const finalTranscriptRef = useRef('')

  const busy = ['uploading', 'transcribing', 'analysing'].includes(stage)

  useEffect(() => {
    if (recording && liveRef.current && streamRef.current) {
      liveRef.current.srcObject = streamRef.current
    }
  }, [recording])

  async function startRecording() {
    setError('')
    setNotice('')
    setMediaURL('')
    setTranscript('')
    setRecipe(null)
    setStage('')
    blobRef.current = null
    finalTranscriptRef.current = ''

    const SpeechRecognition =
      window.SpeechRecognition || window.webkitSpeechRecognition

    if (!SpeechRecognition) {
      setError('Speech recognition is not supported. Please use Google Chrome.')
      return
    }

    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      setError('Your browser does not support audio/video recording.')
      return
    }

    let stream
    let video = true

    try {
      stream = await navigator.mediaDevices.getUserMedia({
        audio: true,
        video: { facingMode: 'environment' },
      })
    } catch {
      try {
        stream = await navigator.mediaDevices.getUserMedia({ audio: true })
        video = false
        setNotice('Camera unavailable. Recording audio only.')
      } catch (err) {
        console.error(err)
        setError('Microphone permission denied or unavailable.')
        return
      }
    }

    try {
      streamRef.current = stream
      setHasVideo(video)

      const mime =
        video && MediaRecorder.isTypeSupported('video/webm;codecs=vp8,opus')
          ? 'video/webm;codecs=vp8,opus'
          : undefined

      const recorder = new MediaRecorder(
        stream,
        mime ? { mimeType: mime } : undefined
      )

      mediaRecorder.current = recorder
      chunks.current = []

      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          chunks.current.push(event.data)
        }
      }

      recorder.onstop = () => {
        const blob = new Blob(chunks.current, {
          type: recorder.mimeType || 'video/webm',
        })

        blobRef.current = blob
        setMediaURL(URL.createObjectURL(blob))

        recorder.stream.getTracks().forEach((track) => track.stop())
        streamRef.current = null
      }

      recorder.start(1000)

      const recognition = new SpeechRecognition()
      recognition.lang = languages[language]
      recognition.continuous = true
      recognition.interimResults = true

      recognition.onresult = (event) => {
        let interim = ''

        for (let i = event.resultIndex; i < event.results.length; i++) {
          const spokenWords = event.results[i][0].transcript

          if (event.results[i].isFinal) {
            finalTranscriptRef.current += spokenWords + ' '
          } else {
            interim += spokenWords
          }
        }

        setTranscript(
          (finalTranscriptRef.current + interim).trim()
        )
      }

      recognition.onerror = (event) => {
        console.error('Speech recognition error:', event.error)
        setNotice(
          'Speech recognition message: ' +
            event.error +
            '. Check your internet and microphone permissions.'
        )
      }

      recognitionRef.current = recognition
      recognition.start()

      setRecording(true)
    } catch (err) {
      console.error(err)

      if (stream) {
        stream.getTracks().forEach((track) => track.stop())
      }

      streamRef.current = null
      recognitionRef.current = null
      setError('Could not start recording: ' + err.message)
    }
  }

  function stopRecording() {
    const recorder = mediaRecorder.current

    if (recognitionRef.current) {
      try {
        recognitionRef.current.stop()
      } catch (err) {
        console.error('Could not stop speech recognition:', err)
      }

      recognitionRef.current = null
    }

    if (recorder?.state === 'recording') {
      recorder.stop()
    }

    setRecording(false)
  }

  async function analyse() {
    const spokenText = transcript.trim()

    if (!mediaURL) {
      setError('Please record your recipe first!')
      return
    }

    if (!spokenText) {
      setError(
        'No speech detected. Please record again and speak clearly.'
      )
      return
    }

    try {
      setError('')
      setRecipe(null)
      setStage('analysing')

      const { job_id } =
        await generateRecipeFromTranscript(spokenText)

      const done = await pollResult(job_id, (job) => {
        setStage(job.status)
        setDemo(!!job.demo)

        if (job.transcript) {
          setTranscript(job.transcript)
        }
      })

      setRecipe(done.recipe)
      setStage('done')
    } catch (err) {
      console.error(err)
      setError('Processing failed: ' + err.message)
      setStage('')
    }
  }

  return (
    <div className="recipe-recorder">
      <div className="recorder-top">
        <div className="recorder-icon">🎙️</div>
        <div>
          <h3>Your kitchen, your voice</h3>
          <p>Record dadi cooking. We read her words and watch her hands.</p>
        </div>
      </div>

      <div className="language-box">
        <label htmlFor="recipe-language">
          🌐 Choose your language
        </label>

        <select
          id="recipe-language"
          value={language}
          onChange={(e) => setLanguage(e.target.value)}
          disabled={recording || busy}
        >
          {Object.keys(languages).map((lang) => (
            <option key={lang} value={lang}>
              {lang}
            </option>
          ))}
        </select>
      </div>

      <div className="recording-panel">
        {recording && hasVideo ? (
          <video
            ref={liveRef}
            className="live-preview"
            autoPlay
            muted
            playsInline
          />
        ) : (
          <div className={`sound-circle ${recording ? 'active' : ''}`}>
            {recording ? '🔴' : '🎤'}
          </div>
        )}

        <h4>
          {recording ? 'Recording your recipe…' : 'Ready to share?'}
        </h4>

        <p>
          {recording
            ? 'Keep her hands and the pan in the frame. Speak naturally.'
            : 'Point the camera at the pan and her hands, then tap record.'}
        </p>

        {!recording ? (
          <button
            className="record-button"
            onClick={startRecording}
            disabled={busy}
          >
            🎙️ Start Recording
          </button>
        ) : (
          <button
            className="record-button stop-button"
            onClick={stopRecording}
          >
            ⏹ Stop Recording
          </button>
        )}
      </div>

      {notice && <p className="upload-message">{notice}</p>}

      {mediaURL && (
        <div className="audio-box">
          <h4>
            {hasVideo ? '🎬 Your recording' : '🎧 Your voice recording'}
          </h4>

          {hasVideo ? (
            <video className="playback" controls src={mediaURL} />
          ) : (
            <audio controls src={mediaURL} />
          )}
        </div>
      )}

      <div className="transcription-panel">
        <div className="transcription-heading">
          <div>
            <span className="step-label">STEP 02</span>
            <h3>Turn your recording into words</h3>
          </div>

          <span className="live-status">
            {busy
              ? '● Working'
              : stage === 'done'
                ? '✓ Done'
                : '○ Ready'}
          </span>
        </div>

        <p className="transcription-description">
          {busy
            ? STAGE_TEXT[stage] || 'Working on your recipe…'
            : 'Speak while recording. Your words will appear below.'}
        </p>

        <button
          className="transcribe-button"
          onClick={analyse}
          disabled={!mediaURL || busy || recording}
        >
          {busy
            ? '⏳ Working on your recipe…'
            : '✨ Transcribe & build recipe'}
        </button>

        <label className="transcript-label" htmlFor="recipe-transcript">
          Transcript
        </label>

        <textarea
          id="recipe-transcript"
          value={transcript}
          onChange={(e) => setTranscript(e.target.value)}
          placeholder="Dadi’s words will appear here…"
          rows={6}
        />

        <div className="transcript-footer">
          <span>
            Automatic speech recognition can make mistakes, especially with
            Hindi food words.
          </span>
          <span>{transcript.length} characters</span>
        </div>

        <p className="upload-message">
          Chrome speech recognition generally needs an internet connection.
          Odia recognition availability may vary.
        </p>
      </div>

      {recipe && (
        <div className="recipe-preview recipe-result">
          <span className="step-label">STEP 03 · YOUR RECIPE</span>

          <h3>
            {recipe.emoji} {recipe.name}
          </h3>

          {demo && (
            <div className="uncertain-box">
              🧪 <b>Demo mode:</b> This is a sample recipe, not generated
              from your recording.
            </div>
          )}

          <p>{recipe.description}</p>

          <h4>Ingredients</h4>

          <ul className="res-list">
            {recipe.ingredients?.map((item, index) => (
              <li key={index}>
                <b>{item.amount}</b> {item.item}
                {item.note ? ` (${item.note})` : ''}

                {item.confidence && item.confidence !== 'high' && (
                  <em className={`conf conf-${item.confidence}`}>
                    {item.confidence === 'low' ? 'verify' : 'approx'}
                  </em>
                )}
              </li>
            ))}
          </ul>

          <h4>Steps</h4>

          <ol className="res-list">
            {recipe.steps?.map((step, index) => (
              <li key={index}>
                {step.instruction}

                {step.cue && (
                  <span className="cue">
                    👀 Look for: {step.cue}
                  </span>
                )}

                {step.timestamp_sec != null && (
                  <small className="ts">
                    {' '}▶ {fmt(step.timestamp_sec)}
                  </small>
                )}
              </li>
            ))}
          </ol>

          {recipe.uncertain?.length > 0 && (
            <div className="uncertain-box">
              <b>⚠️ Please double-check</b>
              <ul>
                {recipe.uncertain.map((item, index) => (
                  <li key={index}>{item}</li>
                ))}
              </ul>
            </div>
          )}

          <button
            className="generate-button"
            onClick={() => onRecipe?.(recipe)}
          >
            💾 Save to my recipes
          </button>
        </div>
      )}

      {error && <div className="error-message">⚠️ {error}</div>}

      <p className="recorder-footer">
        Made with love, just like recipes passed down through generations. ❤️
      </p>
    </div>
  )
}

export default AudioRecorder
