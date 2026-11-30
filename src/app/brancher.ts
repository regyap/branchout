import { Injectable, signal } from '@angular/core';

type Sample = ((input: string, opts?: unknown) => Promise<{ text: string }>) & {
  json?: (input: string, opts?: unknown) => Promise<unknown>;
};

declare global {
  interface Window { claude?: { use: (name: string) => Promise<unknown> } }
}

export interface Branches { summary: string; subtopics: { title: string; blurb: string }[] }

/** Asks Claude (through the artifact's `sample` capability) for deeper subtopics. */
@Injectable({ providedIn: 'root' })
export class Brancher {
  readonly available = signal(false);
  private sample: Sample | null = null;

  constructor() {
    try {
      window.claude?.use('sample').then(s => {
        this.sample = (s as Sample) || null;
        this.available.set(!!s);
      }).catch(() => this.available.set(false));
    } catch { /* not running inside Claude */ }
  }

  async branch(path: string[], existing: string[]): Promise<Branches> {
    if (!this.sample) throw new Error('unavailable');
    const topic = path[path.length - 1];
    const prompt =
`You power a topic explorer where people drill from a broad topic into ever more specific subtopics.
Path so far: ${path.join(' > ')}
Current topic: "${topic}"
${existing.length ? `Already listed (do not repeat): ${existing.join('; ')}` : ''}

Return ONLY JSON, no prose, in exactly this shape:
{"summary":"2 plain sentences explaining ${topic} in the context of the path","subtopics":[{"title":"max 5 words","blurb":"one sentence, max 18 words"}]}
Give 5 distinct subtopics, each narrower than "${topic}" and each worth exploring further. Be accurate and concrete.`;
    const raw = this.sample.json
      ? await this.sample.json(prompt, { modelTier: 'quick' })
      : JSON.parse((await this.sample(prompt, { modelTier: 'quick' })).text.replace(/^[^{]*|[^}]*$/g, ''));
    const v = raw as Partial<Branches>;
    const subtopics = (Array.isArray(v?.subtopics) ? v.subtopics : [])
      .filter(s => s && typeof s.title === 'string')
      .slice(0, 6)
      .map(s => ({ title: String(s.title).slice(0, 60), blurb: String(s.blurb ?? '').slice(0, 200) }));
    if (!subtopics.length) throw new Error('empty');
    return { summary: String(v.summary ?? '').slice(0, 500), subtopics };
  }
}
