// The browser's own Web Speech: free, no key, no account. Read-aloud (speechSynthesis) is in every major browser;
// voice input (SpeechRecognition) only in some, so the assistant shows the mic only where it exists.

interface RecognitionResult { isFinal: boolean; 0: { transcript: string } }
interface RecognitionEvent { resultIndex: number; results: ArrayLike<RecognitionResult> }
interface RecognitionError { error: string }
export interface Recognition {
  lang: string
  interimResults: boolean
  continuous: boolean
  maxAlternatives: number
  start(): void
  stop(): void
  abort(): void
  onresult: ((e: RecognitionEvent) => void) | null
  onerror: ((e: RecognitionError) => void) | null
  onend: (() => void) | null
}
type RecognitionCtor = new () => Recognition

// Looked up when used, not when this file loads: the page may load before the browser exposes them.
const recognitionCtor = (): RecognitionCtor | undefined => {
  if (typeof window === 'undefined') return undefined
  const w = window as unknown as { SpeechRecognition?: RecognitionCtor; webkitSpeechRecognition?: RecognitionCtor }
  return w.SpeechRecognition ?? w.webkitSpeechRecognition
}

export const canListen = () => !!recognitionCtor()
export const canSpeak = () => typeof window !== 'undefined' && 'speechSynthesis' in window && typeof SpeechSynthesisUtterance !== 'undefined'

/** What a recognition error means, in words a visitor can act on. */
export function listenError(code: string): string {
  switch (code) {
    case 'not-allowed':
    case 'service-not-allowed':
      return 'The microphone is blocked for this site. Allow it in the browser’s site settings, or type your question.'
    case 'no-speech':
      return 'I didn’t hear anything. Try again, or type your question.'
    case 'audio-capture':
      return 'No microphone was found. Type your question instead.'
    case 'network':
      return 'The browser’s speech service could not be reached. Type your question instead.'
    case 'aborted':
      return ''
    default:
      return 'Voice input stopped. Type your question instead.'
  }
}

/** Listen for one question. `onText` gets the words so far; `onDone` the final words (or '' when nothing was heard). */
export function listen(onText: (t: string) => void, onDone: (t: string) => void, onError: (message: string) => void): Recognition | null {
  const Ctor = recognitionCtor()
  if (!Ctor) return null
  const r = new Ctor()
  r.lang = 'en-US'
  r.interimResults = true
  r.continuous = false
  r.maxAlternatives = 1
  let text = ''
  let failed = false
  r.onresult = e => {
    text = Array.from(e.results).map(x => x[0].transcript).join(' ').trim()
    onText(text)
  }
  r.onerror = e => { failed = true; const m = listenError(e.error); if (m) onError(m) }
  r.onend = () => onDone(failed ? '' : text)
  r.start()
  return r
}

/** Read text aloud with the browser's voice. Stops anything it was already reading. */
export function speak(text: string, onEnd?: () => void) {
  if (!canSpeak()) return
  speechSynthesis.cancel()
  const u = new SpeechSynthesisUtterance(text.replace(/N·m/g, 'newton metres').replace(/·/g, ',').replace(/×/g, ' times '))
  u.lang = 'en-US'
  u.rate = 1
  if (onEnd) { u.onend = onEnd; u.onerror = onEnd }
  speechSynthesis.speak(u)
}

export function stopSpeaking() {
  if (canSpeak()) speechSynthesis.cancel()
}
