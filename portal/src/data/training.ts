// Where training stands for the streamlined humanoid: every figure is read from the README it links to.
// Simulation results only: no robot has been built or run on hardware yet. Train & deploy and the site assistant read these.

// knossos, the training repo: the S3a run folder, pinned to the commit its figures were read from (23 Dec 2026).
export const S3A = 'https://github.com/rj2910/knossos/blob/399b8e4be37db4b8134cfaef957798575072b052/training/locomotion/results/2026-12-22-humanoid-streamlined-rtx4090-s3a/README.md'
const S3A_SIM2SIM = `${S3A}#on-icarus-v030-23-dec`
const S3A_PUSH = `${S3A}#full-push-test-with-the-motor-limits-capped_pushjson-from-capped_pushpy`
const S3A_DEPLOY = `${S3A}#deploy-checks-22-23-dec-mac-no-pods`
const KNOSSOS = 'https://github.com/rj2910/knossos'
const THESEUS = 'https://github.com/rj2910/theseus'

/** `cost`: the line states a price, so it carries the cost `*`. */
/** The S3a walking policy's top speed in simulation, m/s, from its deploy checks (at a 1.5 m/s command). */
export const S3A_TOP_SPEED = 1.42

export interface Line { what: string; detail: string; src: { label: string; url: string }; cost?: boolean }

export const S3A_LINES: Line[] = [
  { what: 'Training', detail: 'Brax PPO, walk_k1 skill, with the real motor limits and the ankle cranks capped at 52.5 N·m. About 403M steps in about 66 min on one RTX 4090 (about $2.18 of cloud GPU).', src: { label: 'S3a README', url: S3A }, cost: true },
  { what: 'Sim-to-sim', detail: '9 of 9 variants walk the 21 s course in plain MuJoCo on the full model (soft contacts, 85 % motor strength, low friction, a shove, 20 ms delay and more), also re-checked on icarus v0.3.0.', src: { label: 'Sim-to-sim', url: S3A_SIM2SIM } },
  { what: 'Push test', detail: 'With the crank cap: 960 of 990 pushes survived (100 to 400 N, six weights from 46.0 to 47.2 kg). Every push up to 300 N, and every front and back push, stays up.', src: { label: 'Push test', url: S3A_PUSH } },
  { what: 'Top speed', detail: `${S3A_TOP_SPEED} m/s at a 1.5 m/s command.`, src: { label: 'Deploy checks', url: S3A_DEPLOY } },
  { what: 'Deploy checks', detail: 'On theseus’s runtime (MuJoCo backend): ONNX export, parity with training, and the minos contract pass; 10 s at 1.0 m/s and the 21 s course run with no faults.', src: { label: 'Deploy checks', url: S3A_DEPLOY } },
  { what: 'Misses', detail: 'The final eval’s episode length is 980 against a 990 mark, and its velocity error 0.173 m/s against a 0.15 mark.', src: { label: 'S3a README', url: S3A } },
]

export const RUNTIME_LINES: Line[] = [
  { what: 'On the robot', detail: 'The runtime runs the policy at 50 Hz and sends motor commands at 1 kHz, with failsafes for stale sensors, joint limits, tilt and a lost heartbeat.', src: { label: 'theseus', url: THESEUS } },
  { what: 'Walking in the clips', detail: 'The clips on Design use the planned-step (ZMP) walker, nothing learned: it stays up at 0.5 m/s and falls at 0.8 m/s.', src: { label: 'knossos', url: KNOSSOS } },
  { what: 'Computer', detail: 'Not chosen yet. The Build page’s example is an NVIDIA Jetson Orin Nano Super Developer Kit.', src: { label: 'Build: Not chosen yet', url: `${import.meta.env.BASE_URL}build#parts` } },
]

