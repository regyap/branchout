import { Injectable, computed, signal } from '@angular/core';

type Sample = ((input: string, opts?: unknown) => Promise<{ text: string }>) & {
  json?: (input: string, opts?: unknown) => Promise<unknown>;
};

declare global {
  interface Window { claude?: { use: (name: string) => Promise<unknown> } }
}

export interface Branches { summary: string; subtopics: { title: string; blurb: string }[] }

/** Which engine produced (or will produce) the next set of branches. */
export type Engine = 'claude' | 'local' | 'none';

/**
 * Offline fallback models, tried in order. They run fully in the browser with
 * WebLLM (WebGPU) and are only downloaded the first time someone grows a branch
 * without Claude. The q4f16 builds need the GPU's shader-f16 feature; otherwise
 * the q4f32 builds are used.
 */
export const LOCAL_MODELS = [
  { name: 'Qwen2.5 0.5B Instruct', id: 'Qwen2.5-0.5B-Instruct', size: '~0.4 GB' },
  { name: 'Llama 3.2 1B Instruct', id: 'Llama-3.2-1B-Instruct', size: '~0.9 GB' },
] as const;

// Minimal shape of the WebLLM engine we use.
interface LocalEngine {
  chat: { completions: { create: (req: unknown) => Promise<{ choices: { message: { content: string | null } }[] }> } };
}

/**
 * Grows subtopics.
 * 1. Claude (when the app runs as a Claude artifact)
 * 2. A small open model running in the browser (WebLLM + WebGPU)
 * 3. Nothing: the user adds branches by hand
 */
@Injectable({ providedIn: 'root' })
export class Brancher {
  /** Claude is reachable right now. */
  readonly claude = signal(false);
  /** This browser can run a local model (has a working WebGPU adapter). */
  readonly webgpu = signal(false);
  /** Some way of growing branches exists. */
  readonly available = computed(() => this.claude() || this.webgpu());
  readonly engine = computed<Engine>(() => this.claude() ? 'claude' : this.webgpu() ? 'local' : 'none');

  /** Human-readable progress while a local model downloads / loads. */
  readonly status = signal('');
  /** Name of the local model in use, once loaded. */
  readonly localModel = signal('');

  private sample: Sample | null = null;
  private local: Promise<LocalEngine> | null = null;

  constructor() {
    try {
      window.claude?.use('sample').then(s => {
        this.sample = (s as Sample) || null;
        this.claude.set(!!s);
      }).catch(() => this.claude.set(false));
    } catch { /* not running inside Claude */ }
    hasGpu().then(ok => this.webgpu.set(ok));
  }

  async branch(path: string[], existing: string[]): Promise<Branches> {
    const prompt = buildPrompt(path, existing);

    if (this.sample && this.claude()) {
      try {
        const raw = this.sample.json
          ? await this.sample.json(prompt, { modelTier: 'quick' })
          : extractJson((await this.sample(prompt, { modelTier: 'quick' })).text);
        return clean(raw);
      } catch (e) {
        const code = (e as { code?: string })?.code;
        if (code === 'not_granted') this.claude.set(false);
        if (!this.webgpu()) throw e; // no fallback available, surface Claude's error
      }
    }

    if (this.webgpu()) return clean(await this.askLocal(prompt));
    throw Object.assign(new Error('unavailable'), { code: 'unavailable' });
  }

  // ---- local fallback --------------------------------------------------------

  private async askLocal(prompt: string): Promise<unknown> {
    const engine = await this.loadLocal();
    this.status.set(`Thinking with ${this.localModel()} (on your device)…`);
    try {
      const res = await engine.chat.completions.create({
        messages: [
          { role: 'system', content: 'You reply with a single JSON object and nothing else.' },
          { role: 'user', content: prompt },
        ],
        temperature: 0.4,
        max_tokens: 600,
        response_format: { type: 'json_object' },
      });
      return extractJson(res.choices[0]?.message?.content ?? '');
    } finally {
      this.status.set('');
    }
  }

  private loadLocal(): Promise<LocalEngine> {
    if (!this.local) {
      this.local = this.createLocal().catch(err => {
        this.local = null;
        this.status.set('');
        throw err;
      });
    }
    return this.local;
  }

  private async createLocal(): Promise<LocalEngine> {
    // Lazy import: the WebLLM bundle is only downloaded when it's needed.
    const webllm = await import('@mlc-ai/web-llm');
    const quant = (await supportsF16()) ? 'q4f16_1' : 'q4f32_1';
    let lastErr: unknown;

    for (const m of LOCAL_MODELS) {
      const modelId = `${m.id}-${quant}-MLC`;
      try {
        this.status.set(`Loading ${m.name} (${m.size}, first time only)…`);
        const engine = await webllm.CreateMLCEngine(modelId, {
          initProgressCallback: (p: { progress: number }) =>
            this.status.set(`Loading ${m.name} on your device… ${Math.round(p.progress * 100)}%`),
        });
        this.localModel.set(m.name);
        return engine as unknown as LocalEngine;
      } catch (e) {
        lastErr = e; // try the next model
      }
    }
    this.webgpu.set(false);
    throw lastErr ?? new Error('no local model could load');
  }
}

// ---- helpers ------------------------------------------------------------------

function buildPrompt(path: string[], existing: string[]): string {
  const topic = path[path.length - 1];
  return `You power a topic explorer where people drill from a broad topic into ever more specific subtopics.
Path so far: ${path.join(' > ')}
Current topic: "${topic}"
${existing.length ? `Already listed (do not repeat): ${existing.join('; ')}` : ''}

Return ONLY JSON, no prose, in exactly this shape:
{"summary":"2 plain sentences explaining ${topic} in the context of the path","subtopics":[{"title":"max 5 words","blurb":"one sentence, max 18 words"}]}
Give 5 distinct subtopics, each narrower than "${topic}" and each worth exploring further. Be accurate and concrete.`;
}

function extractJson(text: string): unknown {
  const start = text.indexOf('{');
  const end = text.lastIndexOf('}');
  if (start < 0 || end <= start) throw new Error('no json');
  return JSON.parse(text.slice(start, end + 1));
}

function clean(raw: unknown): Branches {
  const v = raw as Partial<Branches>;
  const subtopics = (Array.isArray(v?.subtopics) ? v.subtopics : [])
    .filter(s => s && typeof s.title === 'string' && s.title.trim())
    .slice(0, 6)
    .map(s => ({ title: String(s.title).trim().slice(0, 60), blurb: String(s.blurb ?? '').trim().slice(0, 200) }));
  if (!subtopics.length) throw new Error('empty');
  return { summary: String(v.summary ?? '').slice(0, 500), subtopics };
}

type GpuAdapter = { features: Set<string> } | null;

async function adapter(): Promise<GpuAdapter> {
  try {
    const gpu = (navigator as unknown as { gpu?: { requestAdapter: () => Promise<GpuAdapter> } }).gpu;
    return (await gpu?.requestAdapter()) ?? null;
  } catch {
    return null;
  }
}

async function hasGpu(): Promise<boolean> {
  return !!(await adapter());
}

async function supportsF16(): Promise<boolean> {
  return !!(await adapter())?.features.has('shader-f16');
}
