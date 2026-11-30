import { Component, ElementRef, computed, inject, signal, viewChild } from '@angular/core';
import { NgTemplateOutlet } from '@angular/common';
import { Brancher } from './brancher';
import { TopicNode, newId, starterMaps } from './topics';

const KEY = 'branchout.v1';
const OPEN_KEY = 'branchout.open.v1';

@Component({
  selector: 'app-root',
  imports: [NgTemplateOutlet],
  templateUrl: './app.html',
})
export class App {
  protected readonly ai = inject(Brancher);
  protected readonly maps = signal<TopicNode[]>(this.load());
  protected readonly rootId = signal(this.maps()[0].id);
  /** ids of cards whose branches are showing */
  protected readonly open = signal<Set<string>>(this.loadOpen());
  protected readonly selected = signal<string>(this.maps()[0].id);
  protected readonly busy = signal<Set<string>>(new Set());
  protected readonly error = signal<{ id: string; msg: string } | null>(null);
  protected readonly adding = signal<string | null>(null);
  protected readonly undo = signal<{ parent: TopicNode; node: TopicNode; index: number } | null>(null);
  private readonly tick = signal(0);
  private readonly canvas = viewChild<ElementRef<HTMLElement>>('canvas');

  protected readonly root = computed(() => {
    this.tick();
    return this.maps().find(m => m.id === this.rootId()) ?? this.maps()[0];
  });
  /** ids from the root down to the selected card: drawn as the highlighted path */
  protected readonly lit = computed(() => {
    this.tick();
    const ids: string[] = [];
    const find = (n: TopicNode): boolean => {
      ids.push(n.id);
      if (n.id === this.selected()) return true;
      for (const c of n.children ?? []) if (find(c)) return true;
      ids.pop();
      return false;
    };
    find(this.root());
    return new Set(ids);
  });
  protected readonly total = computed(() => { this.tick(); return this.count(this.root()); });
  protected readonly shown = computed(() => { this.tick(); this.open(); return this.countShown(this.root()); });

  // ---- tree interaction ----
  isOpen(n: TopicNode) { return this.open().has(n.id); }
  isBusy(n: TopicNode) { return this.busy().has(n.id); }
  kids(n: TopicNode) { return n.children?.length ?? 0; }

  toggle(n: TopicNode) {
    this.selected.set(n.id);
    this.error.set(null);
    if (this.isOpen(n)) { this.setOpen(n.id, false); return; }
    if (!this.kids(n) && this.ai.claude()) { this.grow(n); return; }
    this.setOpen(n.id, true);
    this.reveal(n.id);
  }

  async grow(n: TopicNode) {
    if (this.isBusy(n)) return;
    this.selected.set(n.id);
    this.setOpen(n.id, true);
    this.busy.update(s => new Set(s).add(n.id));
    this.error.set(null);
    try {
      const r = await this.ai.branch(this.pathTitles(n), (n.children ?? []).map(c => c.title));
      if (r.summary && !n.summary) n.summary = r.summary;
      n.children = [...(n.children ?? []), ...r.subtopics.map(s => ({ id: newId(), title: s.title, blurb: s.blurb }))];
      this.commit();
      this.reveal(n.id);
    } catch (e: unknown) {
      const code = (e as { code?: string })?.code;
      this.error.set({
        id: n.id, msg: code === 'rate_limited' ? 'Too many requests. Wait a moment and try again.'
          : code === 'not_granted' ? 'Branching with Claude wasn’t allowed. Add branches by hand instead.'
            : this.ai.engine() === 'local' ? 'The on-device model couldn’t grow branches this time. Try again or add one by hand.'
              : 'Couldn’t grow branches this time. Try again or add one by hand.'
      });
      if (!this.kids(n)) this.setOpen(n.id, false);
    } finally {
      this.busy.update(s => { const x = new Set(s); x.delete(n.id); return x; });
    }
  }

  expandAll() {
    const ids = new Set(this.open());
    const walk = (n: TopicNode) => { if (this.kids(n)) { ids.add(n.id); n.children!.forEach(walk); } };
    walk(this.root());
    this.open.set(ids); this.saveOpen();
  }
  collapseAll() {
    const ids = new Set(this.open());
    const walk = (n: TopicNode) => { ids.delete(n.id); (n.children ?? []).forEach(walk); };
    walk(this.root());
    ids.add(this.root().id);
    this.open.set(ids); this.selected.set(this.root().id); this.saveOpen();
  }

  // ---- editing ----
  startTopic(input: HTMLInputElement) {
    const title = input.value.trim();
    if (!title) { input.focus(); return; }
    const node: TopicNode = { id: newId(), title: title.slice(0, 80), blurb: 'A topic you started.', custom: true };
    this.maps.update(m => [node, ...m]);
    this.rootId.set(node.id);
    this.selected.set(node.id);
    input.value = '';
    this.commit();
    if (this.ai.claude()) this.grow(node);
  }
  switchMap(m: TopicNode) {
    this.rootId.set(m.id); this.selected.set(m.id); this.error.set(null);
    this.setOpen(m.id, true);
    try { this.canvas()?.nativeElement.scrollTo({ left: 0, top: 0 }); } catch { /* */ }
  }
  showAdd(n: TopicNode, ev: Event) {
    ev.stopPropagation();
    this.setOpen(n.id, true);
    this.selected.set(n.id);
    this.adding.set(n.id);
    setTimeout(() => document.getElementById('add-' + n.id)?.focus());
  }
  addBranch(n: TopicNode, input: HTMLInputElement) {
    const title = input.value.trim();
    if (!title) { this.adding.set(null); return; }
    n.children = [...(n.children ?? []), { id: newId(), title: title.slice(0, 80), blurb: 'Added by you.', custom: true }];
    input.value = '';
    this.commit();
  }
  remove(parent: TopicNode, n: TopicNode, ev: Event) {
    ev.stopPropagation();
    const index = parent.children!.indexOf(n);
    parent.children = parent.children!.filter(c => c !== n);
    this.undo.set({ parent, node: n, index });
    if (this.lit().has(n.id)) this.selected.set(parent.id);
    this.commit();
  }
  restore() {
    const u = this.undo();
    if (!u) return;
    const list = [...(u.parent.children ?? [])];
    list.splice(u.index, 0, u.node);
    u.parent.children = list;
    this.undo.set(null);
    this.commit();
  }
  deleteMap() {
    if (this.maps().length < 2) return;
    const r = this.root();
    this.maps.update(m => m.filter(x => x !== r));
    this.switchMap(this.maps()[0]);
    this.commit();
  }
  resetAll() {
    this.maps.set(starterMaps());
    this.open.set(new Set(this.maps().map(m => m.id)));
    this.switchMap(this.maps()[0]);
    this.undo.set(null);
    this.commit(); this.saveOpen();
  }

  // ---- helpers ----
  private pathTitles(n: TopicNode): string[] {
    const out: string[] = [];
    const find = (x: TopicNode): boolean => {
      out.push(x.title);
      if (x === n) return true;
      for (const c of x.children ?? []) if (find(c)) return true;
      out.pop();
      return false;
    };
    find(this.root());
    return out.length ? out : [n.title];
  }
  private setOpen(id: string, on: boolean) {
    this.open.update(s => { const x = new Set(s); on ? x.add(id) : x.delete(id); return x; });
    this.saveOpen();
  }
  private reveal(id: string) {
    setTimeout(() => {
      try {
        const el = document.querySelector(`[data-kids="${id}"]`) as HTMLElement | null;
        el?.scrollIntoView({ behavior: 'smooth', block: 'nearest', inline: 'nearest' });
      } catch { /* */ }
    }, 60);
  }
  private count(n: TopicNode): number { return 1 + (n.children ?? []).reduce((a, c) => a + this.count(c), 0); }
  private countShown(n: TopicNode): number {
    return 1 + (this.isOpen(n) ? (n.children ?? []).reduce((a, c) => a + this.countShown(c), 0) : 0);
  }
  private commit() {
    this.tick.update(v => v + 1);
    try { localStorage.setItem(KEY, JSON.stringify(this.maps())); } catch { /* */ }
  }
  private saveOpen() { try { localStorage.setItem(OPEN_KEY, JSON.stringify([...this.open()])); } catch { /* */ } }
  private load(): TopicNode[] {
    try {
      const v = JSON.parse(localStorage.getItem(KEY) || 'null');
      if (Array.isArray(v) && v.length && v[0]?.id) return v;
    } catch { /* */ }
    return starterMaps();
  }
  private loadOpen(): Set<string> {
    try {
      const v = JSON.parse(localStorage.getItem(OPEN_KEY) || 'null');
      if (Array.isArray(v)) return new Set(v.map(String));
    } catch { /* */ }
    const m = this.maps();
    return new Set([...m.map(x => x.id), m[0].children?.[0]?.id ?? '']);
  }
}
